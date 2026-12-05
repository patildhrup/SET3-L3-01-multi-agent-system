"""Agent 3: Analysis Agent - synthesizes findings, trends, pros/cons, conflicts, and gaps. Never searches the web."""

import json

from app.agents.base import BaseAgent
from app.schemas.agent import AnalystInput, AnalystOutput, TokenUsage
from app.schemas.research import FindingItem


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
        sources_payload = [
            {
                "title": s.title,
                "url": s.url,
                "domain": s.domain,
                "relevance_score": s.relevance_score,
                "credibility_score": s.credibility_score,
                "snippet": s.snippet,
                "content_excerpt": s.content[:1800],
            }
            for s in agent_input.sources[:15]
        ]

        previous_payload = [
            {"title": f.title, "summary": f.summary, "evidence_urls": f.evidence_urls}
            for f in agent_input.previous_findings[:10]
        ]

        user_prompt = json.dumps(
            {
                "query": agent_input.query,
                "objective": agent_input.objective,
                "sources": sources_payload,
                "previous_findings": previous_payload,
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
                    evidence_urls=evidence,
                    confidence=max(0.0, min(1.0, float(item.get("confidence") or 0.7))),
                )
            )

        output = AnalystOutput(
            executive_overview=str(raw.get("executive_overview") or ""),
            findings=findings,
            trends=[str(t) for t in (raw.get("trends") or []) if str(t).strip()],
            advantages=[str(a) for a in (raw.get("advantages") or []) if str(a).strip()],
            disadvantages=[str(d) for d in (raw.get("disadvantages") or []) if str(d).strip()],
            conflicts=[str(c) for c in (raw.get("conflicts") or []) if str(c).strip()],
            research_gaps=[str(g) for g in (raw.get("research_gaps") or []) if str(g).strip()],
        )
        return output, tokens, duration_ms

