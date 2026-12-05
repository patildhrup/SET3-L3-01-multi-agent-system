"""Compiled LangGraph StateGraph and async workflow runner."""

import asyncio
import time
from datetime import datetime, timezone
from typing import Optional

from langgraph.graph import END, START, StateGraph

from app.core.config import Settings, get_settings
from app.core.exceptions import WorkflowTimeoutError
from app.core.logging import get_logger
from app.services.event_bus import EventBus, get_event_bus
from app.services.supabase_service import SupabaseService
from app.workflows.edges import route_after_verification
from app.workflows.nodes import WorkflowNodes
from app.workflows.state import ResearchState

logger = get_logger(__name__)


def build_research_graph(nodes: WorkflowNodes):
    """Build and compile the Multi-Agent LangGraph StateGraph."""
    builder = StateGraph(ResearchState)

    builder.add_node("orchestrator", nodes.orchestrator_node)
    builder.add_node("researcher", nodes.research_node)
    builder.add_node("analyst", nodes.analyst_node)
    builder.add_node("fact_checker", nodes.fact_checker_node)
    builder.add_node("report_generator", nodes.report_generator_node)

    builder.add_edge(START, "orchestrator")
    builder.add_edge("orchestrator", "researcher")
    builder.add_edge("researcher", "analyst")
    builder.add_edge("analyst", "fact_checker")

    builder.add_conditional_edges(
        "fact_checker",
        route_after_verification,
        {
            "orchestrator": "orchestrator",
            "report_generator": "report_generator",
        },
    )

    builder.add_edge("report_generator", END)
    return builder.compile()


async def run_research_workflow(
    *,
    session_id: str,
    query: str,
    max_iterations: int = 2,
    max_subtasks: int = 4,
    nodes: Optional[WorkflowNodes] = None,
    settings: Optional[Settings] = None,
    supabase: Optional[SupabaseService] = None,
    event_bus: Optional[EventBus] = None,
) -> ResearchState:
    """Execute the full LangGraph research workflow with timeout and Supabase status tracking."""
    cfg = settings or get_settings()
    bus = event_bus or get_event_bus()
    db = supabase or SupabaseService(cfg)
    wf_nodes = nodes or WorkflowNodes(settings=cfg, supabase=db, event_bus=bus)
    graph = build_research_graph(wf_nodes)

    initial_state: ResearchState = {
        "session_id": session_id,
        "query": query,
        "iteration": 0,
        "max_iterations": max_iterations,
        "max_subtasks": max_subtasks,
        "plan": {},
        "subtasks": [],
        "sources": [],
        "findings": [],
        "trends": [],
        "advantages": [],
        "disadvantages": [],
        "conflicts": [],
        "research_gaps": [],
        "verifications": [],
        "verification_complete": False,
        "needs_additional_research": False,
        "follow_up_queries": [],
        "report": None,
        "total_tokens": 0,
        "completed_tasks": 0,
        "total_tasks": 0,
        "errors": [],
    }

    start_time = time.perf_counter()
    await bus.emit(
        event_type="session_started",
        session_id=session_id,
        status="running",
        task_description=f"Starting multi-agent research for: {query}",
        progress=5,
    )
    if db.is_configured:
        try:
            await db.update_session(session_id, {"status": "running", "progress": 5})
        except Exception as exc:
            logger.warning("Failed to mark session running in Supabase: %s", exc)

    try:
        final_state = await asyncio.wait_for(
            graph.ainvoke(initial_state),
            timeout=cfg.WORKFLOW_TIMEOUT_SECONDS,
        )
        duration_ms = int((time.perf_counter() - start_time) * 1000)

        if db.is_configured:
            try:
                await db.update_session(
                    session_id,
                    {
                        "status": "completed",
                        "current_agent": None,
                        "progress": 100,
                        "total_tokens": int(final_state.get("total_tokens", 0)),
                        "duration_ms": duration_ms,
                        "completed_at": datetime.now(timezone.utc).isoformat(),
                    },
                )
            except Exception as exc:
                logger.warning("Failed to update completed session in Supabase: %s", exc)

        await bus.emit(
            event_type="session_completed",
            session_id=session_id,
            status="completed",
            task_description="Research workflow completed successfully",
            progress=100,
            duration_ms=duration_ms,
            tokens_used=int(final_state.get("total_tokens", 0)),
            completed_tasks=int(final_state.get("completed_tasks", 0)),
            total_tasks=int(final_state.get("total_tasks", 0)),
        )
        return final_state

    except asyncio.TimeoutError as exc:
        duration_ms = int((time.perf_counter() - start_time) * 1000)
        err_msg = f"Workflow timed out after {cfg.WORKFLOW_TIMEOUT_SECONDS}s"
        logger.error(err_msg, extra={"session_id": session_id})
        if db.is_configured:
            try:
                await db.update_session(
                    session_id,
                    {"status": "failed", "error_message": err_msg, "duration_ms": duration_ms},
                )
            except Exception:
                pass
        await bus.emit(
            event_type="session_failed",
            session_id=session_id,
            status="failed",
            error_message=err_msg,
            duration_ms=duration_ms,
        )
        raise WorkflowTimeoutError(err_msg) from exc

    except Exception as exc:
        duration_ms = int((time.perf_counter() - start_time) * 1000)
        err_msg = str(exc)
        logger.exception("Workflow failed: %s", err_msg, extra={"session_id": session_id})
        if db.is_configured:
            try:
                await db.update_session(
                    session_id,
                    {"status": "failed", "error_message": err_msg, "duration_ms": duration_ms},
                )
            except Exception:
                pass
        await bus.emit(
            event_type="session_failed",
            session_id=session_id,
            status="failed",
            error_message=err_msg,
            duration_ms=duration_ms,
        )
        raise

