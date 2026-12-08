"""Agent 3: Analysis Agent - synthesizes findings, trends, pros/cons, conflicts, and gaps.

Context engineering:
- Consumes compacted evidence packs (map-reduce summaries), not raw source dumps.
- Receives only selected, relevance-ranked sources and prior findings summary.
- Preserves source URLs / citation refs for traceability.
"""

import json

from app.agents.base import BaseAgent
from app.schemas.agent import AnalystInput, AnalystOutput, TokenUsage
from app.schemas.research import FindingItem
from app.services.context_service import build_reduced_evidence_pack


class AnalysisAgent(BaseAgent):
    agent_name = "analyst"
    prompt_filename = "analyst.txt"

    async def run(
        self,
        agent_input: AnalystInput,
        *,
        session_id: str | None = None,
    ) -> tuple[AnalystOutput, TokenUsage, int]:
        # Strictly no web search tools or calls permitted in AnalysisAgent.
        evidence_pack = build_reduced_evidence_pack(agent_input.sources, self.settings)

        previous_payload = [
            {
                "title": f.title,
                "summary": f.summary[:300],
                "evidence_urls": (f.evidence_urls or [])[:3],
                "confidence": f.confidence,
            }
            for f in agent_input.previous_findings[:8]
        ]

        user_prompt = json.dumps(
            {
                "query": agent_input.query,
                "objective": agent_input.objective,
                "evidence_pack": evidence_pack,
                "previous_findings_compact": previous_payload,
                "instructions": (
                    "Analyze only the provided compact evidence pack. "
                    "Do not invent facts or URLs. "
                    "Attach evidence_urls using URLs present in citation_index/source_summaries."
                ),
            },
            ensure_ascii=False,
        )

        raw, tokens, duration_ms = await self.invoke_llm(user_prompt, session_id=session_id)

        valid_urls = {s.url for s in agent_input.sources}
        findings: list[FindingItem] = []
        for item in raw.get("findings") or []:
            if not isinstance(item, dict):
                continue
            evidence = [str(u) for u in (item.get("evidence_urls") or []) if str(u) in valid_urls]
            findings.append(
                FindingItem(
                    session_id=session_id,
                    category=str(item.get("category") or "finding"),
                    title=str(item.get("title") or "Research Finding"),
                    summary=str(item.get("summary") or ""),
                    evidence_urls=evidence[:5],
                    confidence=max(0.0, min(1.0, float(item.get("confidence") or 0.7))),
                )
            )

        output = AnalystOutput(
            executive_overview=str(raw.get("executive_overview") or ""),
            findings=findings,
            trends=[str(t) for t in (raw.get("trends") or []) if str(t).strip()][:10],
            advantages=[str(a) for a in (raw.get("advantages") or []) if str(a).strip()][:10],
            disadvantages=[str(d) for d in (raw.get("disadvantages") or []) if str(d).strip()][:10],
            conflicts=[str(c) for c in (raw.get("conflicts") or []) if str(c).strip()][:10],
            research_gaps=[str(g) for g in (raw.get("research_gaps") or []) if str(g).strip()][:10],
        )
        return output, tokens, duration_ms
