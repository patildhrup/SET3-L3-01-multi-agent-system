"""LLM service with NVIDIA (preferred) and OpenRouter fallback.

Includes retry, exponential backoff, timeout handling, token tracking,
and JSON extraction. Provider is selected from settings.
"""

import asyncio
import json
import re
from typing import Any, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import Settings, get_settings
from app.core.exceptions import LLMRateLimitError, LLMServiceError
from app.core.logging import get_logger
from app.schemas.agent import TokenUsage

logger = get_logger(__name__)


def extract_json_payload(raw_text: str) -> dict[str, Any]:
    """Parse JSON from an LLM response, handling reasoning tags, markdown fences, and prose."""
    if not raw_text or not raw_text.strip():
        raise LLMServiceError("LLM returned an empty response.")

    text = re.sub(r"<think>[\s\S]*?</think>", "", raw_text, flags=re.IGNORECASE).strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: locate outermost JSON object
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise LLMServiceError(f"Failed to parse JSON from LLM response: {exc}") from exc

    raise LLMServiceError("LLM response did not contain a valid JSON object.")


def _clip_text(text: str, max_chars: int) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    head = text[: max_chars - 120]
    return head + "\n\n[Context truncated for token budget.]"


class LLMService:
    """Provider-agnostic LLM wrapper with production resilience."""

    def __init__(self, settings: Optional[Settings] = None, client: Any = None):
        self.settings = settings or get_settings()
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client

        provider = self.settings.llm_provider
        if provider == "nvidia":
            if not self.settings.NVIDIA_API_KEY:
                raise LLMServiceError("NVIDIA_API_KEY is not configured in environment.")
            try:
                from langchain_nvidia_ai_endpoints import ChatNVIDIA
            except Exception as exc:
                raise LLMServiceError(
                    "langchain-nvidia-ai-endpoints is not installed. Install it to use NVIDIA_API_KEY.",
                ) from exc

            self._client = ChatNVIDIA(
                model=self.settings.NVIDIA_MODEL,
                api_key=self.settings.NVIDIA_API_KEY,
                temperature=self.settings.NVIDIA_TEMPERATURE,
                timeout=self.settings.NVIDIA_TIMEOUT_SECONDS,
                max_tokens=4096,
            )
            logger.info("LLM provider initialized: NVIDIA (%s)", self.settings.NVIDIA_MODEL)
            return self._client

        # OpenRouter fallback (existing behavior)
        if not self.settings.OPENROUTER_API_KEY:
            raise LLMServiceError("No LLM API key configured. Set NVIDIA_API_KEY or OPENROUTER_API_KEY.")
        try:
            from langchain_openai import ChatOpenAI
        except Exception:
            ChatOpenAI = None

        if ChatOpenAI is not None:
            self._client = ChatOpenAI(
                api_key=self.settings.OPENROUTER_API_KEY,
                base_url="https://openrouter.ai/api/v1",
                model=self.settings.OPENROUTER_MODEL,
                temperature=self.settings.OPENROUTER_TEMPERATURE,
                timeout=self.settings.OPENROUTER_TIMEOUT_SECONDS,
                max_retries=0,
            )
        else:
            # legacy fallback
            from langchain_openrouter import ChatOpenRouter

            self._client = ChatOpenRouter(
                openrouter_api_key=self.settings.OPENROUTER_API_KEY,
                model_name=self.settings.OPENROUTER_MODEL,
                temperature=self.settings.OPENROUTER_TEMPERATURE,
                request_timeout=self.settings.OPENROUTER_TIMEOUT_SECONDS,
                max_retries=0,
            )
        logger.info("LLM provider initialized: OpenRouter-compatible (%s)", self.settings.OPENROUTER_MODEL)
        return self._client

    @staticmethod
    def _extract_tokens(response: Any) -> TokenUsage:
        usage = TokenUsage()
        meta = getattr(response, "usage_metadata", None)
        if isinstance(meta, dict):
            usage.prompt_tokens = int(meta.get("input_tokens", 0) or 0)
            usage.completion_tokens = int(meta.get("output_tokens", 0) or 0)
            usage.total_tokens = int(meta.get("total_tokens", usage.prompt_tokens + usage.completion_tokens) or 0)
            return usage

        resp_meta = getattr(response, "response_metadata", None)
        if isinstance(resp_meta, dict):
            token_usage = resp_meta.get("token_usage") or resp_meta.get("usage") or {}
            if isinstance(token_usage, dict):
                usage.prompt_tokens = int(token_usage.get("prompt_tokens", 0) or token_usage.get("input_tokens", 0) or 0)
                usage.completion_tokens = int(token_usage.get("completion_tokens", 0) or token_usage.get("output_tokens", 0) or 0)
                usage.total_tokens = int(
                    token_usage.get("total_tokens", usage.prompt_tokens + usage.completion_tokens) or 0
                )
        return usage

    @staticmethod
    def _is_rate_limit_error(exc: Exception) -> bool:
        msg = str(exc).lower()
        return "429" in msg or "rate limit" in msg or "rate_limit" in msg or "too many requests" in msg

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        session_id: Optional[str] = None,
        agent_name: Optional[str] = None,
        max_retries: Optional[int] = None,
        timeout_seconds: Optional[float] = None,
    ) -> tuple[dict[str, Any], TokenUsage]:
        """Invoke LLM and return parsed JSON plus token usage with exponential backoff."""
        retries = self.settings.llm_max_retries if max_retries is None else max_retries
        timeout = self.settings.llm_timeout_seconds if timeout_seconds is None else timeout_seconds
        client = self._get_client()

        # Context-budget guard (character-based, provider-agnostic)
        budget = int(getattr(self.settings, "CONTEXT_MAX_PROMPT_CHARS", 28000) or 28000)
        sys_budget = min(6000, max(1500, budget // 4))
        user_budget = max(2000, budget - sys_budget)
        system_prompt = _clip_text(system_prompt, sys_budget)
        user_prompt = _clip_text(user_prompt, user_budget)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]

        last_error: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                response = await asyncio.wait_for(client.ainvoke(messages), timeout=timeout)
                content = getattr(response, "content", response)
                if isinstance(content, list):
                    # Some providers return content blocks
                    content = "\n".join(
                        (part.get("text", "") if isinstance(part, dict) else str(part)) for part in content
                    )
                content = str(content)
                parsed = extract_json_payload(content)
                tokens = self._extract_tokens(response)
                logger.info(
                    "LLM call succeeded (%s)",
                    self.settings.llm_provider,
                    extra={
                        "session_id": session_id,
                        "agent_name": agent_name,
                        "tokens": tokens.total_tokens,
                    },
                )
                return parsed, tokens
            except asyncio.TimeoutError as exc:
                last_error = LLMServiceError(
                    f"LLM request timed out after {timeout}s",
                    retryable=True,
                )
                logger.warning(
                    "LLM timeout on attempt %s/%s: %s",
                    attempt + 1,
                    retries + 1,
                    exc,
                    extra={"session_id": session_id, "agent_name": agent_name},
                )
            except LLMServiceError as exc:
                last_error = exc
                logger.warning(
                    "Invalid LLM JSON on attempt %s/%s: %s",
                    attempt + 1,
                    retries + 1,
                    exc.message,
                    extra={"session_id": session_id, "agent_name": agent_name},
                )
            except Exception as exc:
                if self._is_rate_limit_error(exc):
                    last_error = LLMRateLimitError(str(exc))
                else:
                    last_error = LLMServiceError(f"LLM API failure: {exc}", retryable=True)
                logger.warning(
                    "LLM API error on attempt %s/%s: %s",
                    attempt + 1,
                    retries + 1,
                    exc,
                    extra={"session_id": session_id, "agent_name": agent_name},
                )

            if attempt < retries:
                backoff = min(2.0 ** attempt, 16.0)
                await asyncio.sleep(backoff)

        assert last_error is not None
        raise last_error
