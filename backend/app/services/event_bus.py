"""In-memory asyncio event bus for SSE real-time agent monitoring and reconnection replay."""

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import AsyncIterator

from app.schemas.agent import AgentEvent


class EventBus:
    """Pub/Sub event bus with per-session event history for SSE reconnection."""

    def __init__(self, max_history_per_session: int = 200):
        self._subscribers: dict[str, set[asyncio.Queue[AgentEvent]]] = defaultdict(set)
        self._history: dict[str, list[AgentEvent]] = defaultdict(list)
        self._max_history = max_history_per_session

    async def publish(self, event: AgentEvent) -> None:
        history = self._history[event.session_id]
        history.append(event)
        if len(history) > self._max_history:
            del history[0 : len(history) - self._max_history]

        for queue in list(self._subscribers.get(event.session_id, set())):
            await queue.put(event)

    async def emit(
        self,
        *,
        event_type: str,
        session_id: str,
        status: str,
        agent_name: str | None = None,
        task_description: str | None = None,
        progress: int = 0,
        iteration: int = 1,
        retry_count: int = 0,
        completed_tasks: int = 0,
        total_tasks: int = 0,
        duration_ms: int | None = None,
        tokens_used: int = 0,
        output_summary: dict | None = None,
        error_message: str | None = None,
    ) -> AgentEvent:
        event = AgentEvent(
            event_type=event_type,
            session_id=session_id,
            agent_name=agent_name,
            status=status,
            task_description=task_description,
            progress=progress,
            iteration=iteration,
            retry_count=retry_count,
            completed_tasks=completed_tasks,
            total_tasks=total_tasks,
            duration_ms=duration_ms,
            tokens_used=tokens_used,
            output_summary=output_summary,
            error_message=error_message,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        await self.publish(event)
        return event

    def get_history(self, session_id: str) -> list[AgentEvent]:
        return list(self._history.get(session_id, []))

    async def subscribe(self, session_id: str, replay: bool = True) -> AsyncIterator[AgentEvent]:
        queue: asyncio.Queue[AgentEvent] = asyncio.Queue()
        self._subscribers[session_id].add(queue)
        try:
            if replay:
                for past_event in self.get_history(session_id):
                    yield past_event
            while True:
                event = await queue.get()
                yield event
        finally:
            self._subscribers[session_id].discard(queue)
            if not self._subscribers[session_id]:
                self._subscribers.pop(session_id, None)


_global_event_bus = EventBus()


def get_event_bus() -> EventBus:
    """Return the shared application EventBus instance."""
    return _global_event_bus

