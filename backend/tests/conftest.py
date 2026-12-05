"""Pytest configuration and shared test fixtures."""

import sys
from pathlib import Path
from typing import Any

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings
from app.schemas.agent import TokenUsage


class FakeLLMService:
    """Deterministic mock LLMService returning queued JSON payloads."""

    def __init__(self, responses: list[dict[str, Any]] | None = None):
        self.responses = list(responses or [])
        self.calls: list[dict[str, Any]] = []

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        session_id: str | None = None,
        agent_name: str | None = None,
        max_retries: int | None = None,
        timeout_seconds: float | None = None,
    ) -> tuple[dict[str, Any], TokenUsage]:
        self.calls.append({"agent_name": agent_name, "user_prompt": user_prompt})
        payload = self.responses.pop(0) if self.responses else {}
        return payload, TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150)


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        OPENROUTER_API_KEY="test-openrouter-key",
        TAVILY_API_KEY="test-tavily-key",
        HUGGINGFACE_API_KEY="",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_KEY="test-supabase-key",
        CHROMA_PERSIST_DIRECTORY=str(tmp_path / "chroma_test"),
        MAX_WORKFLOW_ITERATIONS=2,
        MAX_SUBTASKS=3,
        WORKFLOW_TIMEOUT_SECONDS=30.0,
        AGENT_TIMEOUT_SECONDS=15.0,
    )

