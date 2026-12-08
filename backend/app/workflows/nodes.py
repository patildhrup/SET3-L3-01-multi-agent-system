"""LangGraph node implementations coordinating the 5 agents, Supabase, ChromaDB, and SSE.

Context-engineered flow:
- Researcher MAP: each subtask produces compact structured summary + source refs (no raw dump downstream)
- REDUCE: merge subtask summaries into aggregated evidence pack (hierarchical reduction)
- Selective context injection per agent
- Citation/source traceability preserved
"""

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
from app.services.context_service import build_reduced_evidence_pack, source_ref_map
from app.services.event_bus import EventBus, get_event_bus
from app.services.search_service import normalize_url
from app.services.supabase_service import SupabaseService
from app.services.vector_service import VectorService
from app.workflows.state import ResearchState

logger = get_logger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _compact_source_record(source: SourceItem) -> dict[str, Any]:
    """Store compact source record in workflow state (traceable, not raw-full-content heavy)."""
    return {
        "id": source.id,
        "session_id": source.session_id,
        "task_id": source.task_id,
        "title": source.title,
        "url": source.url,
        "domain": source.domain,
        "snippet": (source.snippet or "")[:600],
        # Keep a bounded excerpt for DB/vector traceability; do NOT pass this downstream to LLMs.
        "content": (source.content or "")[:2000],
        "relevance_score": source.relevance_score,
        "credibility_score": source.credibility_score,
        "metadata": source.metadata or {},
    }


def _merge_unique_str(values: list[str], limit: int = 20) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for v in values:
        t = " ".join(str(v).split()).strip()
        if not t:
            continue
        k = t.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(t)
        if len(out) >= limit:
            break
    return out


def _build_map_summary(subtask: ResearchSubTask, result) -> dict[str, Any]:
    """Deterministic MAP summary structure per researcher subtask (citation-preserving)."""
    refs = source_ref_map(result.sources)
    evidence = []
    for idx, src in enumerate(result.sources[:8], start=1):
        ref = refs.get(src.url, {})
        evidence.append(
            {
                "source_id": ref.get("source_id") or f"S{idx}",
                "url": src.url,
                "title": src.title,
                "domain": src.domain,
                "relevance_score": src.relevance_score,
                "credibility_score": src.credibility_score,
            }
        )

    # Key extracts should already include URLs; keep as-is but bounded.
    key_extracts = _merge_unique_str([str(x) for x in (result.key_extracts or [])], limit=8)
    return {
        "subtask_title": subtask.title,
        "subtask_description": subtask.description,
        "summary": str(result.summary or "")[:1200],
        "key_extracts": key_extracts,
        "source_refs": evidence,
        "source_urls": [e["url"] for e in evidence if e.get("url")],
    }


def _reduce_source_summaries(map_summaries: list[dict[str, Any]], *, max_groups: int = 8) -> dict[str, Any]:
    """REDUCE step: combine MAP summaries, dedupe, group by category/domain hints, preserve refs."""
    all_extracts: list[str] = []
    all_urls: list[str] = []
    conflicts: list[str] = []
    categories: dict[str, list[dict[str, Any]]] = {}

    for ms in map_summaries:
        title = str(ms.get("subtask_title") or "General")
        cat = title.lower()
        # simple category bucketing by keywords
        if any(k in cat for k in ["market", "industry", "adoption", "trend"]):
            bucket = "market_trends"
        elif any(k in cat for k in ["technical", "architecture", "performance", "latency", "security"]):
            bucket = "technical"
        elif any(k in cat for k in ["cost", "pricing", "business", "roi"]):
            bucket = "business"
        elif any(k in cat for k in ["risk", "challenge", "limitation", "cons"]):
            bucket = "risks_limitations"
        else:
            bucket = "general"

        categories.setdefault(bucket, []).append(ms)
        all_extracts.extend([str(x) for x in (ms.get("key_extracts") or [])])
        all_urls.extend([str(u) for u in (ms.get("source_urls") or [])])

    grouped = []
    for bucket, items in categories.items():
        bucket_extracts: list[str] = []
        bucket_urls: list[str] = []
        bucket_subtasks: list[str] = []
        for it in items:
            bucket_subtasks.append(str(it.get("subtask_title") or ""))
            bucket_extracts.extend([str(x) for x in (it.get("key_extracts") or [])])
            bucket_urls.extend([str(u) for u in (it.get("source_urls") or [])])
        grouped.append(
            {
                "category": bucket,
                "subtasks": _merge_unique_str(bucket_subtasks, limit=10),
                "key_points": _merge_unique_str(bucket_extracts, limit=6),
                "source_urls": _merge_unique_str(bucket_urls, limit=10),
            }
        )

    # Hierarchical second-level reduction if too many groups
    grouped = sorted(grouped, key=lambda g: len(g.get("key_points") or []), reverse=True)
    if len(grouped) > max_groups:
        head = grouped[: max_groups - 1]
        tail = grouped[max_groups - 1 :]
        tail_points: list[str] = []
        tail_urls: list[str] = []
        tail_subtasks: list[str] = []
        for g in tail:
            tail_points.extend(g.get("key_points") or [])
            tail_urls.extend(g.get("source_urls") or [])
            tail_subtasks.extend(g.get("subtasks") or [])
        head.append(
            {
                "category": "other",
                "subtasks": _merge_unique_str(tail_subtasks, limit=10),
                "key_points": _merge_unique_str(tail_points, limit=6),
                "source_urls": _merge_unique_str(tail_urls, limit=10),
            }
        )
        grouped = head

    return {
        "subtask_count": len(map_summaries),
        "categories": grouped,
        "all_key_points": _merge_unique_str(all_extracts, limit=30),
        "all_source_urls": _merge_unique_str(all_urls, limit=40),
        # conflicts are detected by analyst/fact-checker from evidence pack; keep placeholder for traceability
        "conflicts": conflicts,
    }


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

        # Selective context injection for planner: query + compact gap summary only
        existing_summary = "; ".join(
            str(p.get("summary", ""))[:120] for p in (state.get("source_summaries") or [])[:3]
        )
        if not existing_summary:
            existing_summary = "; ".join(f.get("title", "") for f in (state.get("findings") or [])[:5])

        agent_input = OrchestratorInput(
            query=state["query"],
            iteration=current_iter,
            max_subtasks=int(state.get("max_subtasks", self.settings.MAX_SUBTASKS)),
            existing_findings_summary=existing_summary[:800],
            verification_gaps=_merge_unique_str(gaps, limit=8),
            contradictions=_merge_unique_str(contradictions, limit=8),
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
            res, tok, _dur = await self.researcher.run(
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
            return st, res, tok

        start = time.perf_counter()
        results = await asyncio.gather(*[_run_subtask(st) for st in subtasks], return_exceptions=True)
        duration_ms = int((time.perf_counter() - start) * 1000)

        seen_norm = {normalize_url(u) for u in existing_urls}
        new_sources: list[SourceItem] = []
        tokens_sum = 0
        completed_subtasks = 0
        errors = list(state.get("errors") or [])
        map_summaries = list(state.get("source_summaries") or [])

        for idx, item in enumerate(results):
            if isinstance(item, Exception):
                err_msg = f"Subtask {idx + 1} failed: {item}"
                errors.append(err_msg)
                logger.warning(err_msg, extra={"session_id": session_id, "agent_name": "researcher"})
                continue
            st, res, tok = item
            completed_subtasks += 1
            tokens_sum += tok.total_tokens

            # MAP summary per researcher (structured, citation-preserving)
            map_summaries.append(_build_map_summary(st, res))

            for src in res.sources:
                norm = normalize_url(src.url)
                if norm in seen_norm:
                    continue
                seen_norm.add(norm)
                new_sources.append(src)

        # Persist bounded source records (traceability in DB) but keep state compact
        if new_sources:
            await self._safe_db(
                self.supabase.save_sources(session_id, [s.model_dump(exclude={"id"}) for s in new_sources]),
                "save_sources",
            )

        # Merge compact source records for downstream selection
        merged_state_sources: list[dict[str, Any]] = list(state.get("sources") or [])
        merged_state_sources.extend([_compact_source_record(s) for s in new_sources])

        # Hard cap state size to avoid context bloat across iterations
        # Keep highest-ranked sources
        merged_state_sources = sorted(
            merged_state_sources,
            key=lambda s: (float(s.get("relevance_score", 0.0)) * 0.7 + float(s.get("credibility_score", 0.0)) * 0.3),
            reverse=True,
        )[: max(20, self.settings.CONTEXT_MAX_SOURCES_FOR_ANALYSIS * 3)]

        # REDUCE: aggregate MAP summaries and build compact evidence pack
        reduced_summary = _reduce_source_summaries(map_summaries[-(len(subtasks) + 4):], max_groups=8)
        evidence_pack = build_reduced_evidence_pack([SourceItem(**s) for s in merged_state_sources], self.settings)
        evidence_pack["map_reduce"] = reduced_summary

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
                "total_sources_count": len(merged_state_sources),
                "completed_subtasks": completed_subtasks,
                "map_summaries_count": len(map_summaries),
            },
            completed_tasks=completed_tasks,
            total_tasks=int(state.get("total_tasks", len(subtasks))),
        )

        return {
            "sources": merged_state_sources,
            "source_summaries": map_summaries[-20:],  # bounded
            "evidence_pack": evidence_pack,
            "total_tokens": total_tokens,
            "completed_tasks": completed_tasks,
            "errors": errors,
        }


    async def analyst_node(self, state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        iteration = int(state.get("iteration", 1))
        task_desc = "Synthesizing findings from compacted evidence (map-reduce summaries, no raw dump)"

        exec_id = await self._start_execution(
            session_id,
            AgentName.ANALYST.value,
            task_desc,
            iteration,
            55 if iteration == 1 else 80,
            {"sources_count": len(state.get("sources") or []), "map_summaries": len(state.get("source_summaries") or [])},
        )

        # Selective context injection: compacted source records + reduced evidence pack context
        # (Analyst receives summarized/selected evidence; not raw full-text corpus.)
        sources = [SourceItem(**s) for s in (state.get("sources") or [])]
        prev_findings = [FindingItem(**f) for f in (state.get("findings") or [])][:8]
        objective = (state.get("plan") or {}).get("objective", state["query"])

        # If we have a reduced evidence pack, trim sources to those referenced first for stronger focus.
        evidence_pack = state.get("evidence_pack") or {}
        selected_urls = set((evidence_pack.get("all_source_urls") or []) if isinstance(evidence_pack.get("all_source_urls"), list) else [])
        if not selected_urls:
            for grp in (evidence_pack.get("map_reduce", {}) or {}).get("categories", []) or []:
                for u in grp.get("source_urls") or []:
                    selected_urls.add(str(u))
        if selected_urls:
            focused = [s for s in sources if s.url in selected_urls]
            if focused:
                sources = focused
        # hard cap for prompt safety
        sources = sources[: self.settings.CONTEXT_MAX_SOURCES_FOR_ANALYSIS]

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
                "sources_used": len(sources),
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
        task_desc = "Verifying claims against selective evidence packets (claim-level context)"

        exec_id = await self._start_execution(
            session_id,
            AgentName.FACT_CHECKER.value,
            task_desc,
            iteration,
            75 if iteration == 1 else 88,
            {"findings_count": len(state.get("findings") or [])},
        )

        # Selective context injection: only top relevant sources and top findings.
        all_sources = [SourceItem(**s) for s in (state.get("sources") or [])]
        # Prefer sources referenced by findings/evidence pack
        ref_urls = set()
        for f in (state.get("findings") or [])[:12]:
            for u in (f.get("evidence_urls") or []):
                ref_urls.add(str(u))
        for u in ((state.get("evidence_pack") or {}).get("map_reduce", {}) or {}).get("all_source_urls", []) or []:
            ref_urls.add(str(u))
        prioritized = [s for s in all_sources if s.url in ref_urls]
        remaining = [s for s in all_sources if s.url not in ref_urls]
        sources = (prioritized + remaining)[: self.settings.CONTEXT_MAX_SOURCES_FOR_ANALYSIS]
        findings = [FindingItem(**f) for f in (state.get("findings") or [])][: self.settings.CONTEXT_MAX_FINDINGS_FOR_VERIFICATION]

        retrieved_context: list[dict[str, Any]] = []
        try:
            # semantic retrieval is optional supporting evidence; keep small
            retrieved_context = await asyncio.to_thread(
                self.vector_service.semantic_search,
                state["query"],
                session_id=session_id,
                top_k=5,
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
                "sources_used": len(sources),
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
        task_desc = "Generating 11-section report from verified, citation-preserving context"

        exec_id = await self._start_execution(
            session_id,
            AgentName.REPORT_GENERATOR.value,
            task_desc,
            iteration,
            90,
            {"sources_count": len(state.get("sources") or [])},
        )

        plan = state.get("plan") or {}
        # Selective context injection: only sources referenced by findings/verifications + top-ranked fallback.
        all_sources = [SourceItem(**s) for s in (state.get("sources") or [])]
        ref_urls = set()
        for f in (state.get("findings") or []):
            for u in (f.get("evidence_urls") or []):
                ref_urls.add(str(u))
        for v in (state.get("verifications") or []):
            for u in (v.get("source_urls") or []):
                ref_urls.add(str(u))
        prioritized = [s for s in all_sources if s.url in ref_urls]
        remaining = [s for s in all_sources if s.url not in ref_urls]
        sources = (prioritized + remaining)[:40]

        findings = [FindingItem(**f) for f in (state.get("findings") or [])][:20]
        verifications = [VerificationItem(**v) for v in (state.get("verifications") or [])][: self.settings.CONTEXT_MAX_CLAIMS_FOR_REPORT]

        output, tokens, duration_ms = await self.report_generator.run(
            ReportGeneratorInput(
                session_id=session_id,
                query=state["query"],
                objective=plan.get("objective", state["query"]),
                methodology=plan.get("methodology", "Multi-agent web research and fact verification."),
                sources=sources,
                findings=findings,
                verifications=verifications,
                trends=(state.get("trends") or [])[:10],
                advantages=(state.get("advantages") or [])[:10],
                disadvantages=(state.get("disadvantages") or [])[:10],
                conflicts=(state.get("conflicts") or [])[:10],
                research_gaps=(state.get("research_gaps") or [])[:10],
            )
        )

        saved_report = await self._safe_db(
            self.supabase.save_report(
                session_id,
                {
                    "title": output.title,
                    "executive_summary": output.executive_summary,
                    "sections": output.sections.model_dump(),
                    "markdown_content": output.markdown_content,
                    "citations": [c.model_dump() for c in output.citations],
                    "verified_claims_count": output.verified_claims_count,
                    "total_claims_count": output.total_claims_count,
                    "duration_ms": duration_ms,
                },
            ),
            "save_report",
        )

        report_dict = output.model_dump()
        if isinstance(saved_report, dict) and saved_report.get("id"):
            report_dict["id"] = saved_report["id"]

        total_tokens = int(state.get("total_tokens", 0)) + tokens.total_tokens
        await self._safe_db(
            self.supabase.update_session(
                session_id,
                {
                    "status": "completed",
                    "progress": 100,
                    "current_agent": "completed",
                    "total_tokens": total_tokens,
                    "completed_at": _utc_now(),
                },
            ),
            "finalize_session",
        )

        await self._finish_execution(
            session_id=session_id,
            execution_id=exec_id,
            agent_name=AgentName.REPORT_GENERATOR.value,
            task_description=task_desc,
            iteration=iteration,
            progress=100,
            duration_ms=duration_ms,
            tokens_used=tokens.total_tokens,
            output_summary={
                "title": output.title,
                "citations_count": len(output.citations),
                "verified_claims_count": output.verified_claims_count,
                "report_saved": bool(isinstance(saved_report, dict) and saved_report.get("id")),
            },
            completed_tasks=int(state.get("completed_tasks", 0)),
            total_tasks=int(state.get("total_tasks", 0)),
        )

        await self.event_bus.emit(
            event_type="session_completed",
            session_id=session_id,
            agent_name=None,
            status="completed",
            task_description="Research workflow completed successfully.",
            progress=100,
            iteration=iteration,
            total_tasks=int(state.get("total_tasks", 0)),
            completed_tasks=int(state.get("completed_tasks", 0)),
        )

        return {
            "report": report_dict,
            "total_tokens": total_tokens,
        }
