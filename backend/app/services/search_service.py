"""Tavily Search service with retry/backoff and optional langchain-tavily integration.

Prefers langchain-tavily (TavilySearch / TavilyClient) when installed; falls back to direct HTTP API.
Returns normalized, deduped, ranked SourceItem objects.
"""

import asyncio
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import SearchRateLimitError, SearchServiceError
from app.core.logging import get_logger
from app.schemas.research import SourceItem

logger = get_logger(__name__)

TAVILY_SEARCH_URL = "https://api.tavily.com/search"


def normalize_url(url: str) -> str:
    """Normalize URL for deduplication."""
    cleaned = (url or "").strip()
    parsed = urlparse(cleaned)
    path = parsed.path.rstrip("/")
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}"


def extract_domain(url: str) -> str:
    """Extract domain name from URL."""
    netloc = urlparse(url).netloc.lower()
    return netloc[4:] if netloc.startswith("www.") else netloc


def estimate_credibility(domain: str) -> float:
    """Heuristic domain credibility score in [0.4, 0.95]."""
    if not domain:
        return 0.5
    if domain.endswith((".gov", ".edu", ".ac.uk")):
        return 0.92
    if domain.endswith(".org"):
        return 0.80
    reputable = (
        "arxiv.org",
        "nature.com",
        "science.org",
        "ieee.org",
        "acm.org",
        "nih.gov",
        "who.int",
        "reuters.com",
        "bbc.com",
        "nytimes.com",
        "wsj.com",
        "ft.com",
        "bloomberg.com",
        "techcrunch.com",
        "theverge.com",
        "forbes.com",
        "mckinsey.com",
        "gartner.com",
        "docs.python.org",
        "developer.mozilla.org",
        "learn.microsoft.com",
    )
    if any(domain == d or domain.endswith("." + d) for d in reputable):
        return 0.85
    if domain.endswith(".com") or domain.endswith(".io") or domain.endswith(".ai"):
        return 0.6
    return 0.55


class SearchService:
    """Tavily search wrapper with production safeguards."""

    def __init__(self, settings: Optional[Settings] = None, client: Optional[httpx.AsyncClient] = None):
        self.settings = settings or get_settings()
        self._client = client
        self._tavily_client = None
        self._tavily_tool = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.settings.TAVILY_TIMEOUT_SECONDS)
        return self._client

    def _get_langchain_tavily(self):
        """Lazy init for langchain-tavily client/tool if available."""
        if self._tavily_client is not None or self._tavily_tool is not None:
            return self._tavily_client, self._tavily_tool
        if not self.settings.TAVILY_API_KEY:
            return None, None
        try:
            # Newer package name/API
            from langchain_tavily import TavilySearch  # type: ignore

            self._tavily_tool = TavilySearch(
                max_results=self.settings.TAVILY_MAX_RESULTS,
                api_key=self.settings.TAVILY_API_KEY,
                include_raw_content=True,
            )
            return None, self._tavily_tool
        except Exception:
            pass
        try:
            from tavily import TavilyClient  # type: ignore

            self._tavily_client = TavilyClient(api_key=self.settings.TAVILY_API_KEY)
            return self._tavily_client, None
        except Exception:
            return None, None

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def search(
        self,
        query: str,
        *,
        max_results: Optional[int] = None,
        include_raw_content: bool = True,
        session_id: Optional[str] = None,
    ) -> list[SourceItem]:
        """Search the web via Tavily and return deduped, ranked SourceItem results."""
        if not self.settings.TAVILY_API_KEY:
            raise SearchServiceError("TAVILY_API_KEY is not configured in environment.")

        limit = max_results or self.settings.TAVILY_MAX_RESULTS
        payload = {
            "query": query,
            "max_results": limit,
            "search_depth": "advanced",
            "include_answer": False,
            "include_raw_content": include_raw_content,
            "include_images": False,
        }

        last_error: Optional[Exception] = None
        data: dict[str, Any] | None = None
        for attempt in range(self.settings.TAVILY_MAX_RETRIES + 1):
            try:
                lc_client, lc_tool = self._get_langchain_tavily()
                if lc_tool is not None:
                    # langchain-tavily tool interface
                    result = await asyncio.to_thread(lc_tool.invoke, {"query": query, "max_results": limit})
                    if isinstance(result, dict):
                        data = result
                    elif isinstance(result, list):
                        data = {"results": result}
                    elif isinstance(result, str):
                        # Some tool versions return JSON string
                        import json

                        try:
                            parsed = json.loads(result)
                            data = parsed if isinstance(parsed, dict) else {"results": []}
                        except Exception:
                            data = {"results": []}
                    else:
                        data = {"results": []}
                elif lc_client is not None:
                    data = await asyncio.to_thread(lc_client.search, query=query, max_results=limit, search_depth="advanced", include_raw_content=include_raw_content)
                else:
                    client = await self._get_client()
                    response = await client.post(
                        TAVILY_SEARCH_URL,
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {self.settings.TAVILY_API_KEY}",
                        },
                        json=payload,
                    )

                    if response.status_code == 429:
                        retry_after = float(response.headers.get("Retry-After", "0") or 0)
                        raise SearchRateLimitError(
                            f"Tavily rate limit hit (429). retry_after={retry_after}s",
                            retry_after_seconds=retry_after,
                        )

                    if response.status_code >= 500:
                        raise SearchServiceError(
                            f"Tavily server error {response.status_code}: {response.text[:200]}",
                            retryable=True,
                        )

                    if response.status_code >= 400:
                        raise SearchServiceError(
                            f"Tavily request failed {response.status_code}: {response.text[:300]}",
                            retryable=False,
                        )

                    data = response.json()

                raw_results = (data or {}).get("results") or []
                parsed = self._parse_results(raw_results)
                logger.info(
                    "Tavily search returned %s unique results",
                    len(parsed),
                    extra={"session_id": session_id, "agent_name": "researcher"},
                )
                return parsed

            except SearchRateLimitError as exc:
                last_error = exc
                delay = exc.retry_after_seconds or min(2.0 ** attempt, 16.0)
                logger.warning(
                    "Tavily rate-limited (attempt %s/%s), sleeping %.1fs",
                    attempt + 1,
                    self.settings.TAVILY_MAX_RETRIES + 1,
                    delay,
                    extra={"session_id": session_id, "agent_name": "researcher"},
                )
                if attempt < self.settings.TAVILY_MAX_RETRIES:
                    await asyncio.sleep(delay)
            except (httpx.TimeoutException, httpx.NetworkError, SearchServiceError) as exc:
                retryable = not isinstance(exc, SearchServiceError) or exc.retryable
                last_error = exc
                logger.warning(
                    "Tavily search error (attempt %s/%s): %s",
                    attempt + 1,
                    self.settings.TAVILY_MAX_RETRIES + 1,
                    exc,
                    extra={"session_id": session_id, "agent_name": "researcher"},
                )
                if retryable and attempt < self.settings.TAVILY_MAX_RETRIES:
                    await asyncio.sleep(min(2.0 ** attempt, 16.0))
                elif not retryable:
                    break
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "Unexpected Tavily search error (attempt %s/%s): %s",
                    attempt + 1,
                    self.settings.TAVILY_MAX_RETRIES + 1,
                    exc,
                    extra={"session_id": session_id, "agent_name": "researcher"},
                )
                if attempt < self.settings.TAVILY_MAX_RETRIES:
                    await asyncio.sleep(min(2.0 ** attempt, 16.0))

        raise SearchServiceError(f"Tavily search failed after retries: {last_error}")

    def _parse_results(self, raw_results: list[dict[str, Any]]) -> list[SourceItem]:
        """Normalize, dedupe, score, and rank raw Tavily results."""
        seen_urls: set[str] = set()
        items: list[SourceItem] = []

        for rank, result in enumerate(raw_results):
            url = str(result.get("url") or "").strip()
            if not url:
                continue
            normalized = normalize_url(url)
            if normalized in seen_urls:
                continue
            seen_urls.add(normalized)

            domain = extract_domain(url)
            credibility = estimate_credibility(domain)
            # Tavily may return 'score' (0-1) or not; fall back to rank heuristic
            raw_score = result.get("score")
            try:
                relevance = float(raw_score) if raw_score is not None else max(0.35, 1.0 - (rank * 0.08))
            except (TypeError, ValueError):
                relevance = max(0.35, 1.0 - (rank * 0.08))
            relevance = max(0.0, min(1.0, relevance))

            content = str(result.get("raw_content") or result.get("content") or "").strip()
            snippet = str(result.get("content") or result.get("snippet") or "").strip()

            items.append(
                SourceItem(
                    title=str(result.get("title") or "Untitled source").strip(),
                    url=url,
                    domain=domain,
                    snippet=snippet[:1200],
                    content=content[:15000],
                    relevance_score=round(relevance, 4),
                    credibility_score=round(credibility, 4),
                    metadata={
                        "published_date": result.get("published_date"),
                        "score": raw_score,
                        "rank": rank,
                    },
                )
            )

        # Rank by combined relevance + credibility
        items.sort(key=lambda s: (s.relevance_score * 0.7 + s.credibility_score * 0.3), reverse=True)
        return items
