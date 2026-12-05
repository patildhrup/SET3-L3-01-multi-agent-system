"""Agent 5: Report Generator Agent - creates the 11-section structured & Markdown report."""

import json

from app.agents.base import BaseAgent
from app.schemas.agent import TokenUsage
from app.schemas.report import (
    CitationItem,
    ReportGeneratorInput,
    ReportGeneratorOutput,
    ReportSections,
)
from app.schemas.research import VerificationStatus
from app.services.report_service import ReportService


class ReportGeneratorAgent(BaseAgent):
    agent_name = "report_generator"
    prompt_filename = "report_generator.txt"

    async def run(
        self,
        agent_input: ReportGeneratorInput,
    ) -> tuple[ReportGeneratorOutput, TokenUsage, int]:
        citations = [
            CitationItem(
                index=idx + 1,
                title=s.title,
                url=s.url,
                domain=s.domain,
                relevance_score=s.relevance_score,
            )
            for idx, s in enumerate(agent_input.sources[:25])
        ]

        user_prompt = json.dumps(
            {
                "query": agent_input.query,
                "objective": agent_input.objective,
                "methodology": agent_input.methodology,
                "findings": [
                    {
                        "title": f.title,
                        "summary": f.summary,
                        "evidence_urls": f.evidence_urls,
                    }
                    for f in agent_input.findings[:15]
                ],
                "verifications": [
                    {
                        "claim": v.claim,
                        "status": v.status.value,
                        "evidence_summary": v.evidence_summary,
                        "source_urls": v.source_urls,
                        "contradiction_notes": v.contradiction_notes,
                    }
                    for v in agent_input.verifications[:20]
                ],
                "trends": agent_input.trends,
                "advantages": agent_input.advantages,
                "disadvantages": agent_input.disadvantages,
                "conflicts": agent_input.conflicts,
                "research_gaps": agent_input.research_gaps,
                "citations": [c.model_dump() for c in citations],
            },
            ensure_ascii=False,
        )

        raw, tokens, duration_ms = await self.invoke_llm(user_prompt, session_id=agent_input.session_id)

        raw_sections = raw.get("sections") if isinstance(raw.get("sections"), dict) else {}
        sections = ReportSections(
            executive_summary=str(raw_sections.get("executive_summary") or ""),
            research_objective=str(raw_sections.get("research_objective") or agent_input.objective),
            research_methodology=str(raw_sections.get("research_methodology") or agent_input.methodology),
            key_findings=str(raw_sections.get("key_findings") or ""),
            detailed_analysis=str(raw_sections.get("detailed_analysis") or ""),
            industry_trends=str(raw_sections.get("industry_trends") or ""),
            advantages_and_disadvantages=str(raw_sections.get("advantages_and_disadvantages") or ""),
            verified_facts=str(raw_sections.get("verified_facts") or ""),
            contradictions_and_limitations=str(raw_sections.get("contradictions_and_limitations") or ""),
            conclusion=str(raw_sections.get("conclusion") or ""),
            references_and_citations=str(raw_sections.get("references_and_citations") or ""),
        )

        title = str(raw.get("title") or f"Research Report: {agent_input.query}")
        markdown_content = ReportService.build_markdown(title, sections, citations)

        verified_count = sum(
            1 for v in agent_input.verifications if v.status == VerificationStatus.VERIFIED
        )

        output = ReportGeneratorOutput(
            title=title,
            executive_summary=sections.executive_summary or "Executive summary generated from verified findings.",
            sections=sections,
            markdown_content=markdown_content,
            citations=citations,
            verified_claims_count=verified_count,
            total_claims_count=len(agent_input.verifications),
        )
        return output, tokens, duration_ms

