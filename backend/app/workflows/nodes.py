"""LangGraph node implementations coordinating the 5 agents, Supabase, ChromaDB, and SSE."""

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Optional

from app.agents import (
    AnalysisAgent,
    FactCheckerAgent,
    OrchestratorAgent,
    ReportGeneratorAgent,
    ResearchAgent,
)
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.schemas.agent import (
    AgentName,
    AnalystInput,
    FactCheckerInput,
    OrchestratorInput,
    ResearcherInput,
)
from app.schemas.report import ReportGeneratorInput
from app.schemas.research import (
    FindingItem,
    ResearchSubTask,
    SourceItem,
    VerificationItem,
    VerificationStatus,
)
from app.services.event_bus import EventBus, get_event_bus
from app.services.search_service import normalize_url
from app.services.supabase_service import SupabaseService
from app.services.vector_service import VectorService
from app.workflows.state import ResearchState

logger = get_logger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkflowNodes:
    """Encapsulates all LangGraph nodes and their shared dependencies."""

    def __init__(
        self,
        *,
        settings: Optional[Settings] = None,
        orchestrator: Optional[OrchestratorAgent] = None,
        researcher: Optional[ResearchAgent] = None,
        analyst: Optional[AnalysisAgent] = None,
        fact_checker: Optional[FactCheckerAgent] = None,
        report_generator: Optional[ReportGeneratorAgent] = None,
        supabase: Optional[SupabaseService] = None,
        vector_service: Optional[VectorService] = None,
        event_bus: Optional[EventBus] = None,
    ):
        self.settings = settings or get_settings()
        self.supabase = supabase or SupabaseService(self.settings)
        self.vector_service = vector_service or VectorService(self.settings)
        self.event_bus = event_bus or get_event_bus()

        self.orchestrator = orchestrator or OrchestratorAgent(settings=self.settings)
        self.researcher = researcher or ResearchAgent(
            vector_service=self.vector_service, settings=self.settings
        )
        self.analyst = analyst or AnalysisAgent(settings=self.settings)
        self.fact_checker = fact_checker or FactCheckerAgent(settings=self.settings)
        self.report_generator = report_generator or ReportGeneratorAgent(settings=self.settings)

    async def _safe_db(self, coro, context: str) -> Any:
        if not self.supabase.is_configured:
            coro.close()
            return None
        try:
            return await coro
        except Exception as exc:
            logger.warning("Supabase non-fatal error (%s): %s", context, exc)
            return None

    async def _start_execution(
        self,
        session_id: str,
        agent_name: str,
        task_description: str,
        iteration: int,
        progress: int,
        input_summary: dict[str, Any],
    ) -> Optional[str]:
        await self.event_bus.emit(
            event_type="agent_started",
            session_id=session_id,
            agent_name=agent_name,
            status="running",
            task_description=task_description,
            progress=progress,
            iteration=iteration,
        )
        await self._safe_db(
            self.supabase.update_session(
                session_id,
                {"current_agent": agent_name, "progress": progress, "iteration_count": iteration},
            ),
            "update_session",
        )
        row = await self._safe_db(
            self.supabase.create_agent_execution(
                {
                    "session_id": session_id,
                    "agent_name": agent_name,
                    "task_description": task_description,
                    "status": "running",
                    "iteration": iteration,
                    "input_summary": input_summary,
                    "started_at": _utc_now(),
                }
            ),
            "create_agent_execution",
        )
        return row.get("id") if isinstance(row, dict) else None

    async def _finish_execution(
        self,
        *,
        session_id: str,
        execution_id: Optional[str],
        agent_name: str,
        task_description: str,
        iteration: int,
        progress: int,
        duration_ms: int,
        tokens_used: int,
        output_summary: dict[str, Any],
        completed_tasks: int = 0,
        total_tasks: int = 0,
    ) -> None:
        if execution_id:
            await self._safe_db(
                self.supabase.update_agent_execution(
                    execution_id,
                    {
                        "status": "completed",
                        "output_summary": output_summary,
                        "tokens_used": tokens_used,
                        "duration_ms": duration_ms,
                        "completed_at": _utc_now(),
                    },
                ),
                "update_agent_execution",
            )
        await self.event_bus.emit(
            event_type="agent_completed",
            session_id=session_id,
            agent_name=agent_name,
            status="completed",
            task_description=task_description,
            progress=progress,
            iteration=iteration,
            completed_tasks=completed_tasks,
            total_tasks=total_tasks,
            duration_ms=duration_ms,
            tokens_used=tokens_used,
            output_summary=output_summary,
        )

    async def orchestrator_node(self, state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        # Increment iteration when looping back after verification
        current_iter = int(state.get("iteration", 0)) + 1
        task_desc = (
            "Designing initial research plan and decomposing query into parallel subtasks"
            if current_iter == 1
            else f"Planning targeted follow-up research (iteration {current_iter})"
        )
        exec_id = await self._start_execution(
            session_id,
            AgentName.ORCHESTRATOR.value,
            task_desc,
            current_iter,
            10 if current_iter == 1 else 55,
            {"query": state["query"], "iteration": current_iter},
        )

        verifications = state.get("verifications") or []
        gaps = [
            v["claim"]
            for v in verifications
            if v.get("status") in (VerificationStatus.UNVERIFIED.value, VerificationStatus.PARTIALLY_VERIFIED.value)
        ]
        contradictions = [
            v["claim"]
            for v in verifications
            if v.get("status") == VerificationStatus.CONTRADICTED.value
        ]
        if state.get("follow_up_queries"):
            gaps.extend(state["follow_up_queries"])

        existing_summary = "; ".join(f.get("title", "") for f in (state.get("findings") or [])[:5])

        agent_input = OrchestratorInput(
            query=state["query"],
            iteration=current_iter,
            max_subtasks=int(state.get("max_subtasks", self.settings.MAX_SUBTASKS)),
            existing_findings_summary=existing_summary,
            verification_gaps=gaps,
            contradictions=contradictions,
        )
        output, tokens, duration_ms = await self.orchestrator.run(agent_input, session_id=session_id)

        subtask_dicts = [t.model_dump() for t in output.plan.subtasks]
        saved_tasks = await self._safe_db(
            self.supabase.create_tasks(session_id, subtask_dicts),
            "create_tasks",
        )
        if isinstance(saved_tasks, list) and len(saved_tasks) == len(subtask_dicts):
            for idx, saved in enumerate(saved_tasks):
                if isinstance(saved, dict) and saved.get("id"):
                    subtask_dicts[idx]["id"] = saved["id"]

        plan_dict = output.plan.model_dump()
        await self._safe_db(
            self.supabase.update_session(
                session_id,
                {"research_plan": plan_dict, "iteration_count": current_iter},
            ),
            "save_plan",
        )

        total_tokens = int(state.get("total_tokens", 0)) + tokens.total_tokens
        total_tasks = int(state.get("total_tasks", 0)) + len(subtask_dicts)

        await self._finish_execution(
            session_id=session_id,
            execution_id=exec_id,
            agent_name=AgentName.ORCHESTRATOR.value,
            task_description=task_desc,
            iteration=current_iter,
            progress=20 if current_iter == 1 else 62,
            duration_ms=duration_ms,
            tokens_used=tokens.total_tokens,
            output_summary={
                "objective": output.plan.objective,
                "subtasks_count": len(subtask_dicts),
                "reasoning": output.reasoning[:300],
            },
            completed_tasks=int(state.get("completed_tasks", 0)),
            total_tasks=total_tasks,
        )

        return {
            "iteration": current_iter,
            "plan": plan_dict,
            "subtasks": subtask_dicts,
            "total_tokens": total_tokens,
            "total_tasks": total_tasks,
        }

    async def research_node(self, state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        iteration = int(state.get("iteration", 1))
        subtasks = state.get("subtasks") or []
        task_desc = f"Executing {len(subtasks)} parallel web research subtasks via Tavily"

        exec_id = await self._start_execution(
            session_id,
            AgentName.RESEARCHER.value,
            task_desc,
            iteration,
            30 if iteration == 1 else 68,
            {"subtasks_count": len(subtasks)},
        )

        existing_sources = [SourceItem(**s) for s in (state.get("sources") or [])]
        existing_urls = [s.url for s in existing_sources]

        async def _run_subtask(st_dict: dict[str, Any]):
            st = ResearchSubTask(**st_dict)
            t0 = time.perf_counter()
            res, tok, dur = await self.researcher.run(
                ResearcherInput(
                    session_id=session_id,
                    query=state["query"],
                    subtask=st,
                    existing_urls=existing_urls,
                )
            )
            if st.id:
                await self._safe_db(
                    self.supabase.update_task(
                        st.id,
                        {
                            "status": "completed",
                            "result_summary": res.summary[:1000],
                            "duration_ms": int((time.perf_counter() - t0) * 1000),
                            "completed_at": _utc_now(),
                        },
                    ),
                    "update_task",
                )
            return res, tok, dur

        start = time.perf_counter()
        results = await asyncio.gather(*[_run_subtask(st) for st in subtasks], return_exceptions=True)
        duration_ms = int((time.perf_counter() - start) * 1000)

        seen_norm = {normalize_url(u) for u in existing_urls}
        new_sources: list[SourceItem] = []
        tokens_sum = 0
        completed_subtasks = 0
        errors = list(state.get("errors") or [])

        for idx, item in enumerate(results):
            if isinstance(item, Exception):
                err_msg = f"Subtask {idx + 1} failed: {item}"
                errors.append(err_msg)
                logger.warning(err_msg, extra={"session_id": session_id, "agent_name": "researcher"})
                continue
            res, tok, _ = item
            completed_subtasks += 1
            tokens_sum += tok.total_tokens
            for src in res.sources:
                norm = normalize_url(src.url)
                if norm not in seen_norm:
                    seen_norm.add(norm)
                    new_sources.append(src)

        if new_sources:
            await self._safe_db(
                self.supabase.save_sources(session_id, [s.model_dump(exclude={"id"}) for s in new_sources]),
                "save_sources",
            )

        all_sources = existing_sources + new_sources
        total_tokens = int(state.get("total_tokens", 0)) + tokens_sum
        completed_tasks = int(state.get("completed_tasks", 0)) + completed_subtasks

        await self._finish_execution(
            session_id=session_id,
            execution_id=exec_id,
            agent_name=AgentName.RESEARCHER.value,
            task_description=task_desc,
            iteration=iteration,
            progress=45 if iteration == 1 else 75,
            duration_ms=duration_ms,
            tokens_used=tokens_sum,
            output_summary={
                "new_sources_count": len(new_sources),
                "total_sources_count": len(all_sources),
                "completed_subtasks": completed_subtasks,
            },
            completed_tasks=completed_tasks,
            total_tasks=int(state.get("total_tasks", len(subtasks))),
        )

        return {
            "sources": [s.model_dump() for s in all_sources],
            "total_tokens": total_tokens,
            "completed_tasks": completed_tasks,
            "errors": errors,
        }

    async def analyst_node(self, state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        iteration = int(state.get("iteration", 1))
        task_desc = "Synthesizing findings, trends, pros/cons, and identifying conflicts/gaps"

        exec_id = await self._start_execution(
            session_id,
            AgentName.ANALYST.value,
            task_desc,
            iteration,
            55 if iteration == 1 else 80,
            {"sources_count": len(state.get("sources") or [])},
        )

        sources = [SourceItem(**s) for s in (state.get("sources") or [])]
        prev_findings = [FindingItem(**f) for f in (state.get("findings") or [])]
        objective = (state.get("plan") or {}).get("objective", state["query"])

        output, tokens, duration_ms = await self.analyst.run(
            AnalystInput(
                query=state["query"],
                objective=objective,
                sources=sources,
                previous_findings=prev_findings,
            ),
            session_id=session_id,
        )

        if output.findings:
            await self._safe_db(
                self.supabase.save_findings(
                    session_id,
                    [f.model_dump(exclude={"id"}) for f in output.findings],
                ),
                "save_findings",
            )

        total_tokens = int(state.get("total_tokens", 0)) + tokens.total_tokens

        await self._finish_execution(
            session_id=session_id,
            execution_id=exec_id,
            agent_name=AgentName.ANALYST.value,
            task_description=task_desc,
            iteration=iteration,
            progress=68 if iteration == 1 else 84,
            duration_ms=duration_ms,
            tokens_used=tokens.total_tokens,
            output_summary={
                "findings_count": len(output.findings),
                "trends_count": len(output.trends),
                "conflicts_count": len(output.conflicts),
                "gaps_count": len(output.research_gaps),
            },
            completed_tasks=int(state.get("completed_tasks", 0)),
            total_tasks=int(state.get("total_tasks", 0)),
        )

        return {
            "findings": [f.model_dump() for f in output.findings],
            "trends": output.trends,
            "advantages": output.advantages,
            "disadvantages": output.disadvantages,
            "conflicts": output.conflicts,
            "research_gaps": output.research_gaps,
            "total_tokens": total_tokens,
        }

    async def fact_checker_node(self, state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        iteration = int(state.get("iteration", 1))
        task_desc = "Extracting factual claims and verifying against source evidence & ChromaDB"

        exec_id = await self._start_execution(
            session_id,
            AgentName.FACT_CHECKER.value,
            task_desc,
            iteration,
            75 if iteration == 1 else 88,
            {"findings_count": len(state.get("findings") or [])},
        )

        sources = [SourceItem(**s) for s in (state.get("sources") or [])]
        findings = [FindingItem(**f) for f in (state.get("findings") or [])]

        retrieved_context: list[dict[str, Any]] = []
        try:
            retrieved_context = await asyncio.to_thread(
                self.vector_service.semantic_search,
                state["query"],
                session_id=session_id,
                top_k=8,
            )
        except Exception as exc:
            logger.warning("Vector retrieval warning in fact_checker: %s", exc)

        output, tokens, duration_ms = await self.fact_checker.run(
            FactCheckerInput(
                query=state["query"],
                findings=findings,
                sources=sources,
                retrieved_context=retrieved_context,
            ),
            session_id=session_id,
        )

        if output.verifications:
            await self._safe_db(
                self.supabase.save_verifications(
                    session_id,
                    [v.model_dump(exclude={"id"}) for v in output.verifications],
                ),
                "save_verifications",
            )

        total_claims = len(output.verifications)
        verified_claims = sum(
            1 for v in output.verifications if v.status == VerificationStatus.VERIFIED
        )
        ratio = (verified_claims / total_claims) if total_claims > 0 else 1.0
        verification_complete = (
            ratio >= self.settings.MIN_VERIFICATION_RATIO and not output.needs_additional_research
        )

        total_tokens = int(state.get("total_tokens", 0)) + tokens.total_tokens

        await self._finish_execution(
            session_id=session_id,
            execution_id=exec_id,
            agent_name=AgentName.FACT_CHECKER.value,
            task_description=task_desc,
            iteration=iteration,
            progress=85 if verification_complete else 55,
            duration_ms=duration_ms,
            tokens_used=tokens.total_tokens,
            output_summary={
                "total_claims": total_claims,
                "verified_claims": verified_claims,
                "verification_ratio": round(ratio, 2),
                "needs_additional_research": output.needs_additional_research,
            },
            completed_tasks=int(state.get("completed_tasks", 0)),
            total_tasks=int(state.get("total_tasks", 0)),
        )

        return {
            "verifications": [v.model_dump() for v in output.verifications],
            "verification_complete": verification_complete,
            "needs_additional_research": output.needs_additional_research,
            "follow_up_queries": output.follow_up_queries,
            "total_tokens": total_tokens,
        }

    async def report_generator_node(self, state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        iteration = int(state.get("iteration", 1))
        task_desc = "Generating 11-section structured research report and saving to Supabase"

        exec_id = await self._start_execution(
            session_id,
            AgentName.REPORT_GENERATOR.value,
            task_desc,
            iteration,
            90,
            {"sources_count": len(state.get("sources") or [])},
        )

        plan = state.get("plan") or {}
        sources = [SourceItem(**s) for s in (state.get("sources") or [])]
        findings = [FindingItem(**f) for f in (state.get("findings") or [])]
        verifications = [VerificationItem(**v) for v in (state.get("verifications") or [])]

        output, tokens, duration_ms = await self.report_generator.run(
            ReportGeneratorInput(
                session_id=session_id,
                query=state["query"],
                objective=plan.get("objective", state["query"]),
                methodology=plan.get("methodology", "Multi-agent web research and fact verification."),
                sources=sources,
                findings=findings,
                verifications=verifications,
                trends=state.get("trends") or [],
                advantages=state.get("advantages") or [],
                disadvantages=state.get("disadvantages") or [],
                conflicts=state.get("conflicts") or [],
                research_gaps=state.get("research_gaps") or [],
            )
        )

        report_payload = {
            "title": output.title,
            "executive_summary": output.executive_summary,
            "markdown_content": output.markdown_content,
            "sections": output.sections.model_dump(),
            "citations": [c.model_dump() for c in output.citations],
            "verified_claims_count": output.verified_claims_count,
            "total_claims_count": output.total_claims_count,
            "duration_ms": duration_ms,
        }
        saved_report = await self._safe_db(
            self.supabase.save_report(session_id, report_payload),
            "save_report",
        )
        if isinstance(saved_report, dict) and saved_report.get("id"):
            report_payload["id"] = saved_report["id"]
            report_payload["session_id"] = session_id

        total_tokens = int(state.get("total_tokens", 0)) + tokens.total_tokens

        await self._finish_execution(
            session_id=session_id,
            execution_id=exec_id,
            agent_name=AgentName.REPORT_GENERATOR.value,
            task_description=task_desc,
            iteration=iteration,
            progress=98,
            duration_ms=duration_ms,
            tokens_used=tokens.total_tokens,
            output_summary={
                "report_title": output.title,
                "verified_claims": output.verified_claims_count,
                "total_claims": output.total_claims_count,
            },
            completed_tasks=int(state.get("completed_tasks", 0)),
            total_tasks=int(state.get("total_tasks", 0)),
        )

        await self.event_bus.emit(
            event_type="report_ready",
            session_id=session_id,
            agent_name=AgentName.REPORT_GENERATOR.value,
            status="completed",
            task_description="Research report generated and saved",
            progress=99,
            iteration=iteration,
            output_summary={"report_id": report_payload.get("id"), "title": output.title},
        )

        return {
            "report": report_payload,
            "total_tokens": total_tokens,
        }

