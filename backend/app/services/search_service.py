"""Tavily Search API service with retry, exponential backoff, deduplication, and ranking."""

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
    cleaned = url.strip()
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
        "reuters.com",
        "bloomberg.com",
        "ft.com",
        "wsj.com",
        "github.com",
        "docs.python.org",
        "developer.mozilla.org",
    )
    if any(domain == r or domain.endswith(f".{r}") for r in reputable):
        return 0.90
    return 0.65


class SearchService:
    """Async Tavily Search client with resilience and source normalization."""

    def __init__(self, settings: Optional[Settings] = None, http_client: Optional[httpx.AsyncClient] = None):
        self.settings = settings or get_settings()
        self._http_client = http_client

    async def search(
        self,
        query: str,
        *,
        max_results: Optional[int] = None,
        search_depth: str = "advanced",
        session_id: Optional[str] = None,
    ) -> list[SourceItem]:
        """Execute a Tavily search query and return ranked, deduplicated SourceItems."""
        if not self.settings.TAVILY_API_KEY:
            raise SearchServiceError("TAVILY_API_KEY is not configured in environment.")

        limit = max_results or self.settings.TAVILY_MAX_RESULTS
        payload = {
            "api_key": self.settings.TAVILY_API_KEY,
            "query": query,
            "search_depth": search_depth,
            "max_results": limit,
            "include_raw_content": True,
            "include_answer": False,
        }

        retries = self.settings.TAVILY_MAX_RETRIES
        timeout = self.settings.TAVILY_TIMEOUT_SECONDS
        last_error: Optional[Exception] = None

        for attempt in range(retries + 1):
            try:
                data = await self._post_search(payload, timeout)
                results = data.get("results", []) or []
                sources = self._normalize_and_rank(results, session_id=session_id)
                logger.info(
                    "Tavily search succeeded",
                    extra={"session_id": session_id, "agent_name": "researcher"},
                )
                return sources
            except SearchRateLimitError as exc:
                last_error = exc
            except SearchServiceError as exc:
                last_error = exc
                if not exc.retryable:
                    raise
            except httpx.TimeoutException as exc:
                last_error = SearchServiceError(f"Tavily search timed out after {timeout}s", retryable=True)
                logger.warning("Tavily timeout on attempt %s/%s: %s", attempt + 1, retries + 1, exc)
            except httpx.HTTPError as exc:
                last_error = SearchServiceError(f"Tavily HTTP error: {exc}", retryable=True)
                logger.warning("Tavily HTTP error on attempt %s/%s: %s", attempt + 1, retries + 1, exc)

            if attempt < retries:
                await asyncio.sleep(min(2.0 ** attempt, 12.0))

        assert last_error is not None
        raise last_error

    async def _post_search(self, payload: dict[str, Any], timeout: float) -> dict[str, Any]:
        if self._http_client is not None:
            response = await self._http_client.post(TAVILY_SEARCH_URL, json=payload, timeout=timeout)
        else:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(TAVILY_SEARCH_URL, json=payload)

        if response.status_code == 429:
            raise SearchRateLimitError("Tavily API rate limit exceeded (HTTP 429).")
        if response.status_code in (401, 403):
            raise SearchServiceError(
                f"Tavily authentication failed (HTTP {response.status_code}). Check TAVILY_API_KEY.",
                retryable=False,
            )
        if response.status_code >= 500:
            raise SearchServiceError(f"Tavily server error (HTTP {response.status_code}).", retryable=True)
        if response.status_code >= 400:
            raise SearchServiceError(
                f"Tavily client error (HTTP {response.status_code}): {response.text}",
                retryable=False,
            )

        return response.json()

    @staticmethod
    def _normalize_and_rank(results: list[dict[str, Any]], session_id: Optional[str] = None) -> list[SourceItem]:
        seen: set[str] = set()
        items: list[SourceItem] = []

        for raw in results:
            url = (raw.get("url") or "").strip()
            if not url:
                continue
            norm = normalize_url(url)
            if norm in seen:
                continue
            seen.add(norm)

            domain = extract_domain(url)
            title = (raw.get("title") or domain or url).strip()
            snippet = (raw.get("content") or "").strip()
            raw_content = (raw.get("raw_content") or snippet).strip()
            score = float(raw.get("score") or 0.5)
            score = max(0.0, min(1.0, score))

            items.append(
                SourceItem(
                    session_id=session_id,
                    title=title,
                    url=url,
                    domain=domain,
                    snippet=snippet[:1000],
                    content=raw_content[:6000],
                    relevance_score=round(score, 4),
                    credibility_score=estimate_credibility(domain),
                    metadata={
                        "published_date": raw.get("published_date"),
                        "normalized_url": norm,
                    },
                )
            )

        items.sort(key=lambda s: (s.relevance_score * 0.7 + s.credibility_score * 0.3), reverse=True)
        return items

