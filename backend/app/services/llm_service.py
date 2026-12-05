"""OpenRouter LLM service with retry, exponential backoff, rate-limit handling, and token tracking."""

import asyncio
import json
import re
from typing import Any, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openrouter import ChatOpenRouter

from app.core.config import Settings, get_settings
from app.core.exceptions import LLMRateLimitError, LLMServiceError
from app.core.logging import get_logger
from app.schemas.agent import TokenUsage

logger = get_logger(__name__)


def extract_json_payload(raw_text: str) -> dict[str, Any]:
    """Parse JSON from an LLM response, handling reasoning tags, markdown code fences, and prose."""
    if not raw_text or not raw_text.strip():
        raise LLMServiceError("LLM returned an empty response.")

    text = re.sub(r"<think>[\s\S]*?</think>", "", raw_text, flags=re.IGNORECASE).strip()
    # Strip ```json ... ``` or ``` ... ```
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


class LLMService:
    """Wrapper around OpenRouter ChatOpenRouter with production resilience."""

    def __init__(self, settings: Optional[Settings] = None, client: Any = None):
        self.settings = settings or get_settings()
        self._client = client

    def _get_client(self) -> ChatOpenRouter:
        if self._client is not None:
            return self._client
        if not self.settings.OPENROUTER_API_KEY:
            raise LLMServiceError("OPENROUTER_API_KEY is not configured in environment.")
        self._client = ChatOpenRouter(
            openrouter_api_key=self.settings.OPENROUTER_API_KEY,
            model_name=self.settings.OPENROUTER_MODEL,
            temperature=self.settings.OPENROUTER_TEMPERATURE,
            request_timeout=self.settings.OPENROUTER_TIMEOUT_SECONDS,
            max_retries=0,  # Managed explicitly below with exponential backoff
        )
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
                usage.prompt_tokens = int(token_usage.get("prompt_tokens", 0) or 0)
                usage.completion_tokens = int(token_usage.get("completion_tokens", 0) or 0)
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
        """Invoke Groq LLM and return parsed JSON plus token usage with exponential backoff."""
        retries = self.settings.OPENROUTER_MAX_RETRIES if max_retries is None else max_retries
        timeout = self.settings.OPENROUTER_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds
        client = self._get_client()

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]

        last_error: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                response = await asyncio.wait_for(client.ainvoke(messages), timeout=timeout)
                content = getattr(response, "content", str(response))
                parsed = extract_json_payload(content)
                tokens = self._extract_tokens(response)
                logger.info(
                    "Groq LLM call succeeded",
                    extra={
                        "session_id": session_id,
                        "agent_name": agent_name,
                        "tokens": tokens.total_tokens,
                    },
                )
                return parsed, tokens
            except asyncio.TimeoutError as exc:
                last_error = LLMServiceError(
                    f"Groq LLM request timed out after {timeout}s",
                    retryable=True,
                )
                logger.warning(
                    "Groq LLM timeout on attempt %s/%s: %s",
                    attempt + 1,
                    retries + 1,
                    exc,
                    extra={"session_id": session_id, "agent_name": agent_name},
                )
            except LLMServiceError as exc:
                # Invalid JSON response: retry once or twice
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
                    last_error = LLMServiceError(f"Groq API failure: {exc}", retryable=True)
                logger.warning(
                    "Groq API error on attempt %s/%s: %s",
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

