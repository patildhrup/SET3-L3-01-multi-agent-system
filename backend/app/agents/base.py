"""Base agent class with prompt loading, timeout enforcement, and token tracking."""

import asyncio
import time
from pathlib import Path
from typing import Any, Optional

from app.core.config import Settings, get_settings
from app.core.exceptions import AgentExecutionError
from app.core.logging import get_logger
from app.schemas.agent import TokenUsage
from app.services.llm_service import LLMService

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


class BaseAgent:
    """Shared base class for all specialized research agents."""

    agent_name: str = "base"
    prompt_filename: str = ""

    def __init__(self, llm_service: Optional[LLMService] = None, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.llm_service = llm_service or LLMService(self.settings)
        self.logger = get_logger(f"agent.{self.agent_name}")

    def load_prompt(self) -> str:
        path = PROMPTS_DIR / self.prompt_filename
        if not path.exists():
            raise AgentExecutionError(f"Prompt file missing for {self.agent_name}: {path}")
        return path.read_text(encoding="utf-8").strip()

    async def invoke_llm(
        self,
        user_prompt: str,
        *,
        session_id: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ) -> tuple[dict[str, Any], TokenUsage, int]:
        """Run the agent's prompt against Groq LLM with timeout and timing."""
        system_prompt = self.load_prompt()
        timeout = timeout_seconds or self.settings.AGENT_TIMEOUT_SECONDS
        start = time.perf_counter()
        try:
            payload, tokens = await asyncio.wait_for(
                self.llm_service.generate_json(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    session_id=session_id,
                    agent_name=self.agent_name,
                ),
                timeout=timeout,
            )
            duration_ms = int((time.perf_counter() - start) * 1000)
            return payload, tokens, duration_ms
        except asyncio.TimeoutError as exc:
            raise AgentExecutionError(
                f"Agent '{self.agent_name}' exceeded timeout of {timeout}s",
                retryable=True,
            ) from exc

