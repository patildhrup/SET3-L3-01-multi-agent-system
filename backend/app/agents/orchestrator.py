"""Agent 1: Orchestrator Agent - decomposes queries, plans research, and routes follow-ups."""

import json

from app.agents.base import BaseAgent
from app.schemas.agent import OrchestratorInput, OrchestratorOutput, TokenUsage
from app.schemas.research import ResearchPlan, ResearchSubTask


class OrchestratorAgent(BaseAgent):
    agent_name = "orchestrator"
    prompt_filename = "orchestrator.txt"

    async def run(
        self,
        agent_input: OrchestratorInput,
        *,
        session_id: str | None = None,
    ) -> tuple[OrchestratorOutput, TokenUsage, int]:
        user_prompt = json.dumps(
            {
                "query": agent_input.query,
                "iteration": agent_input.iteration,
                "max_subtasks": agent_input.max_subtasks,
                "existing_findings_summary": agent_input.existing_findings_summary,
                "verification_gaps": agent_input.verification_gaps,
                "contradictions": agent_input.contradictions,
                "instruction": (
                    "Create an initial research plan with parallelizable subtasks."
                    if agent_input.iteration == 1
                    else "Create targeted follow-up subtasks ONLY to resolve the listed verification gaps and contradictions."
                ),
            },
            ensure_ascii=False,
        )

        raw, tokens, duration_ms = await self.invoke_llm(user_prompt, session_id=session_id)

        raw_subtasks = raw.get("subtasks") or []
        subtasks: list[ResearchSubTask] = []
        for idx, item in enumerate(raw_subtasks[: agent_input.max_subtasks]):
            if not isinstance(item, dict):
                continue
            queries = [str(q).strip() for q in (item.get("search_queries") or []) if str(q).strip()]
            if not queries:
                queries = [f"{agent_input.query} {item.get('title', '')}".strip()]
            subtasks.append(
                ResearchSubTask(
                    title=str(item.get("title") or f"Subtask {idx + 1}"),
                    description=str(item.get("description") or agent_input.query),
                    search_queries=queries[:3],
                    priority=max(1, min(5, int(item.get("priority") or (idx + 1)))),
                    status="pending",
                )
            )

        if not subtasks:
            subtasks.append(
                ResearchSubTask(
                    title="Core Topic Investigation",
                    description=f"Investigate core facts and evidence for: {agent_input.query}",
                    search_queries=[agent_input.query],
                    priority=1,
                    status="pending",
                )
            )

        plan = ResearchPlan(
            objective=str(raw.get("objective") or f"Research and verify key facts regarding: {agent_input.query}"),
            scope=str(raw.get("scope") or "Comprehensive multi-source investigation"),
            methodology=str(
                raw.get("methodology")
                or "Parallel web search via Tavily, vector indexing in ChromaDB, cross-source analysis, and claim-level fact verification."
            ),
            subtasks=subtasks,
            gaps_to_address=[str(g) for g in (raw.get("gaps_to_address") or []) if str(g).strip()],
        )

        output = OrchestratorOutput(
            plan=plan,
            reasoning=str(raw.get("reasoning") or ""),
            additional_queries_needed=bool(raw.get("additional_queries_needed", True)),
        )
        return output, tokens, duration_ms

