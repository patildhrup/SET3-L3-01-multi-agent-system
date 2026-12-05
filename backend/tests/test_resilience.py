"""Tests for retry, exponential backoff, rate-limit handling, timeouts, and invalid JSON."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest

from app.core.exceptions import LLMRateLimitError, LLMServiceError, SearchRateLimitError
from app.services.llm_service import LLMService, extract_json_payload
from app.services.search_service import SearchService


def test_extract_json_payload_handles_fences_and_invalid():
    parsed = extract_json_payload('Here is the result:\n```json\n{"ok": true}\n```')
    assert parsed == {"ok": True}

    with pytest.raises(LLMServiceError):
        extract_json_payload("Not json at all")


@pytest.mark.asyncio
async def test_llm_retries_on_rate_limit_and_recovers(test_settings, monkeypatch):
    async def no_sleep(_):
        return None

    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    attempts = 0

    class FlakyClient:
        async def ainvoke(self, _messages):
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                raise RuntimeError("429 Too Many Requests rate_limit")
            return SimpleNamespace(content='{"status": "recovered"}', usage_metadata={"total_tokens": 42})

    service = LLMService(settings=test_settings, client=FlakyClient())
    data, tokens = await service.generate_json("sys", "user", max_retries=2)
    assert data == {"status": "recovered"}
    assert tokens.total_tokens == 42
    assert attempts == 2


@pytest.mark.asyncio
async def test_llm_raises_rate_limit_after_exhausting_retries(test_settings, monkeypatch):
    async def no_sleep(_):
        return None

    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    class Always429Client:
        async def ainvoke(self, _messages):
            raise RuntimeError("HTTP 429 rate limit exceeded")

    service = LLMService(settings=test_settings, client=Always429Client())
    with pytest.raises(LLMRateLimitError):
        await service.generate_json("sys", "user", max_retries=1)


@pytest.mark.asyncio
async def test_llm_timeout_handling(test_settings):
    class SlowClient:
        async def ainvoke(self, _messages):
            await asyncio.sleep(1.0)
            return SimpleNamespace(content="{}")

    service = LLMService(settings=test_settings, client=SlowClient())
    with pytest.raises(LLMServiceError, match="timed out"):
        await service.generate_json("sys", "user", max_retries=0, timeout_seconds=0.05)


@pytest.mark.asyncio
async def test_tavily_rate_limit_retry(test_settings, monkeypatch):
    async def no_sleep(_):
        return None

    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return httpx.Response(429, json={"error": "rate limit"})
        return httpx.Response(
            200,
            json={"results": [{"title": "T", "url": "https://example.com", "content": "Body", "score": 0.8}]},
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        service = SearchService(settings=test_settings, http_client=client)
        sources = await service.search("test query")
        assert len(sources) == 1
        assert call_count == 2

    # Exhausted 429
    always_429 = httpx.MockTransport(lambda req: httpx.Response(429, json={"error": "limit"}))
    async with httpx.AsyncClient(transport=always_429) as client:
        service = SearchService(settings=test_settings, http_client=client)
        with pytest.raises(SearchRateLimitError):
            await service.search("test query")

