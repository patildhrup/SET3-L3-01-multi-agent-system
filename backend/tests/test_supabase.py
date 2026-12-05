"""Supabase repository unit tests using httpx.MockTransport."""

import httpx
import pytest

from app.core.exceptions import SupabaseServiceError
from app.services.supabase_service import SupabaseService


@pytest.mark.asyncio
async def test_supabase_crud_operations(test_settings):
    seen_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.method, request.url.path))
        if request.method == "POST":
            return httpx.Response(201, json=[{"id": "sess-1", "query": "AI", "status": "pending"}])
        if request.method == "GET":
            return httpx.Response(200, json=[{"id": "sess-1", "query": "AI", "status": "completed"}])
        if request.method == "PATCH":
            return httpx.Response(200, json=[{"id": "sess-1", "status": "completed"}])
        if request.method == "DELETE":
            return httpx.Response(204, text="")
        return httpx.Response(200, json=[])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        repo = SupabaseService(settings=test_settings, http_client=client)
        created = await repo.create_session("sess-1", "AI")
        assert created["id"] == "sess-1"

        fetched = await repo.get_session("sess-1")
        assert fetched["status"] == "completed"

        updated = await repo.update_session("sess-1", {"status": "completed"})
        assert updated["status"] == "completed"

        assert await repo.delete_session("sess-1") is True

    assert ("POST", "/rest/v1/research_sessions") in seen_requests


@pytest.mark.asyncio
async def test_supabase_error_handling(test_settings):
    transport = httpx.MockTransport(lambda req: httpx.Response(500, text="Internal DB Error"))
    async with httpx.AsyncClient(transport=transport) as client:
        repo = SupabaseService(settings=test_settings, http_client=client)
        with pytest.raises(SupabaseServiceError, match="HTTP 500"):
            await repo.list_sessions()

