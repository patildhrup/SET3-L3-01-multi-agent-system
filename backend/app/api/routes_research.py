"""Research workflow, session, and SSE streaming API routes."""

import asyncio
import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.core.config import Settings, get_settings
from app.core.exceptions import SupabaseServiceError
from app.core.logging import get_logger
from app.schemas.research import (
    SessionDetailResponse,
    SessionStatus,
    SessionStatusResponse,
    StartResearchRequest,
    StartResearchResponse,
)
from app.services.event_bus import EventBus, get_event_bus
from app.services.supabase_service import SupabaseService
from app.services.vector_service import VectorService
from app.workflows.research_graph import run_research_workflow

logger = get_logger(__name__)
router = APIRouter(prefix="/research", tags=["Research"])

# Keep strong references to background tasks so they are not garbage-collected mid-run
_active_tasks: dict[str, asyncio.Task] = {}


def _validate_session_id(session_id: str) -> str:
    try:
        return str(uuid.UUID(session_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid session id '{session_id}'.") from exc


def get_supabase(settings: Settings = Depends(get_settings)) -> SupabaseService:
    return SupabaseService(settings)


def get_vector_service(settings: Settings = Depends(get_settings)) -> VectorService:
    return VectorService(settings)


def get_bus() -> EventBus:
    return get_event_bus()


@router.get("")
async def list_research_sessions(
    limit: int = 50,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[dict[str, Any]]:
    """List recent research sessions."""
    try:
        return await supabase.list_sessions(limit=limit)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc


@router.post("/start", response_model=StartResearchResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_research(
    payload: StartResearchRequest,
    settings: Settings = Depends(get_settings),
    supabase: SupabaseService = Depends(get_supabase),
    bus: EventBus = Depends(get_bus),
) -> StartResearchResponse:
    """Start a new multi-agent research workflow asynchronously."""
    session_id = str(uuid.uuid4())
    try:
        await supabase.create_session(
            session_id=session_id,
            query=payload.query,
            max_iterations=payload.max_iterations,
        )
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc

    async def _runner() -> None:
        try:
            await run_research_workflow(
                session_id=session_id,
                query=payload.query,
                max_iterations=payload.max_iterations,
                max_subtasks=payload.max_subtasks,
                settings=settings,
                supabase=supabase,
                event_bus=bus,
            )
        except Exception as exc:
            logger.error("Background research task failed: %s", exc, extra={"session_id": session_id})
        finally:
            _active_tasks.pop(session_id, None)

    task = asyncio.create_task(_runner(), name=f"research-{session_id}")
    _active_tasks[session_id] = task

    return StartResearchResponse(
        session_id=session_id,
        status=SessionStatus.PENDING,
        query=payload.query,
        message="Research workflow started.",
    )


@router.get("/{session_id}", response_model=SessionDetailResponse)
async def get_research_detail(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> SessionDetailResponse:
    """Retrieve full research session details, plan, tasks, and counts."""
    session_id = _validate_session_id(session_id)
    try:
        session = await supabase.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail=f"Research session '{session_id}' not found.")

        tasks_res, sources_res, findings_res, verifications_res, report_res = await asyncio.gather(
            supabase.get_tasks(session_id),
            supabase.get_sources(session_id),
            supabase.get_findings(session_id),
            supabase.get_verifications(session_id),
            supabase.get_report_by_session(session_id),
            return_exceptions=True,
        )

        def _ok(value: Any, fallback: Any) -> Any:
            if isinstance(value, Exception):
                logger.warning("Session detail subresource failed for %s: %s", session_id, value)
                return fallback
            return value

        tasks = _ok(tasks_res, [])
        sources = _ok(sources_res, [])
        findings = _ok(findings_res, [])
        verifications = _ok(verifications_res, [])
        report = _ok(report_res, None)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc

    return SessionDetailResponse(
        session_id=session["id"],
        query=session["query"],
        status=SessionStatus(session.get("status", "pending")),
        current_agent=session.get("current_agent"),
        progress=int(session.get("progress", 0)),
        iteration_count=int(session.get("iteration_count", 0)),
        max_iterations=int(session.get("max_iterations", 2)),
        total_tokens=int(session.get("total_tokens", 0)),
        error_message=session.get("error_message"),
        duration_ms=session.get("duration_ms"),
        created_at=session.get("created_at"),
        updated_at=session.get("updated_at"),
        completed_at=session.get("completed_at"),
        research_plan=session.get("research_plan") or {},
        tasks=tasks,
        sources_count=len(sources),
        findings_count=len(findings),
        verification_count=len(verifications),
        has_report=report is not None,
    )


@router.get("/{session_id}/status", response_model=SessionStatusResponse)
async def get_research_status(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> SessionStatusResponse:
    """Retrieve current execution status for a research session."""
    session_id = _validate_session_id(session_id)
    try:
        session = await supabase.get_session(session_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc

    if not session:
        raise HTTPException(status_code=404, detail=f"Research session '{session_id}' not found.")

    return SessionStatusResponse(
        session_id=session["id"],
        query=session["query"],
        status=SessionStatus(session.get("status", "pending")),
        current_agent=session.get("current_agent"),
        progress=int(session.get("progress", 0)),
        iteration_count=int(session.get("iteration_count", 0)),
        max_iterations=int(session.get("max_iterations", 2)),
        total_tokens=int(session.get("total_tokens", 0)),
        error_message=session.get("error_message"),
        duration_ms=session.get("duration_ms"),
        created_at=session.get("created_at"),
        updated_at=session.get("updated_at"),
        completed_at=session.get("completed_at"),
    )


@router.get("/{session_id}/agents")
async def get_session_agents(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[dict[str, Any]]:
    """Retrieve agent execution history for a session."""
    session_id = _validate_session_id(session_id)
    try:
        return await supabase.get_agent_executions(session_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc


@router.get("/{session_id}/sources")
async def get_session_sources(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[dict[str, Any]]:
    """Retrieve gathered research sources for a session."""
    session_id = _validate_session_id(session_id)
    try:
        return await supabase.get_sources(session_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc


@router.get("/{session_id}/findings")
async def get_session_findings(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[dict[str, Any]]:
    """Retrieve analytical findings for a session."""
    session_id = _validate_session_id(session_id)
    try:
        return await supabase.get_findings(session_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc


@router.get("/{session_id}/verification")
async def get_session_verification(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[dict[str, Any]]:
    """Retrieve claim verification results for a session."""
    session_id = _validate_session_id(session_id)
    try:
        return await supabase.get_verifications(session_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc


@router.get("/{session_id}/report")
async def get_session_report(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
) -> dict[str, Any]:
    """Retrieve the final research report for a session."""
    session_id = _validate_session_id(session_id)
    try:
        report = await supabase.get_report_by_session(session_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc

    if not report:
        raise HTTPException(status_code=404, detail="Report not yet available for this session.")
    return report


@router.get("/{session_id}/stream")
async def stream_session_events(
    session_id: str,
    request: Request,
    bus: EventBus = Depends(get_bus),
) -> StreamingResponse:
    """Server-Sent Events stream for real-time agent monitoring with reconnection replay."""
    session_id = _validate_session_id(session_id)

    async def event_generator():
        yield "retry: 3000\n\n"
        sub = bus.subscribe(session_id, replay=True)
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(anext(sub), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                except StopAsyncIteration:
                    break
                except asyncio.CancelledError:
                    break

                payload = json.dumps(event.model_dump(), ensure_ascii=False)
                yield f"event: {event.event_type}\ndata: {payload}\n\n"
                if event.event_type in ("session_completed", "session_failed"):
                    break
        finally:
            await sub.aclose()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/{session_id}")
async def delete_research_session(
    session_id: str,
    supabase: SupabaseService = Depends(get_supabase),
    vector_service: VectorService = Depends(get_vector_service),
) -> dict[str, Any]:
    """Delete a research session from Supabase and its vectors from ChromaDB."""
    session_id = _validate_session_id(session_id)
    task = _active_tasks.pop(session_id, None)
    if task and not task.done():
        task.cancel()

    try:
        await supabase.delete_session(session_id)
    except SupabaseServiceError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc

    try:
        await asyncio.to_thread(vector_service.delete_session_vectors, session_id)
    except Exception as exc:
        logger.warning("ChromaDB cleanup warning for %s: %s", session_id, exc)

    return {"deleted": True, "session_id": session_id}
