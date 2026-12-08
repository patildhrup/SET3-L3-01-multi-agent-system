"""Agent 5: Report Generator Agent - creates the 11-section structured report.

Context engineering:
- Receives only compact analysis + verified claims + citation index.
- Never receives raw source-content dumps.
- Preserves citation references and blocks invented citation URLs.
"""

import json
import re

from app.agents.base import BaseAgent
from app.schemas.agent import TokenUsage
from app.schemas.report import (
    CitationItem,
    ReportGeneratorInput,
    ReportGeneratorOutput,
    ReportSections,
)
from app.schemas.research import VerificationStatus
from app.services.context_service import build_report_context
from app.services.report_service import ReportService


class ReportGeneratorAgent(BaseAgent):
    agent_name = "report_generator"
    prompt_filename = "report_generator.txt"

    async def run(
        self,
        agent_input: ReportGeneratorInput,
    ) -> tuple[ReportGeneratorOutput, TokenUsage, int]:
        # Build citation index from actual sources only (traceability preserved).
        citations = [
            CitationItem(
                index=idx + 1,
                title=s.title,
                url=s.url,
                domain=s.domain,
                relevance_score=s.relevance_score,
            )
            for idx, s in enumerate(agent_input.sources[:40])
        ]
        valid_urls = {c.url for c in citations}

        report_context = build_report_context(
            query=agent_input.query,
            objective=agent_input.objective,
            methodology=agent_input.methodology,
            findings=agent_input.findings,
            verifications=agent_input.verifications,
            sources=agent_input.sources,
            settings=self.settings,
            trends=agent_input.trends,
            advantages=agent_input.advantages,
            disadvantages=agent_input.disadvantages,
            conflicts=agent_input.conflicts,
            research_gaps=agent_input.research_gaps,
        )

        user_prompt = json.dumps(
            {
                **report_context,
                "instructions": (
                    "Write the report using only the provided context. "
                    "Use inline numeric citations like [1] that refer to citation_index.ref_index. "
                    "Do not invent sources, URLs, or citation numbers. "
                    "If evidence is insufficient, state the limitation clearly."
                ),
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

        # Guardrail: ensure references section contains only known citations.
        refs_lines = []
        for c in citations[:25]:
            refs_lines.append(f"[{c.index}] {c.title} - {c.url}")
        if refs_lines:
            sections.references_and_citations = "\n".join(refs_lines)

        # Guardrail: remove invented citation markers that point outside known range.
        max_ref = len(citations)

        def _sanitize_citations(text: str) -> str:
            def repl(match: re.Match[str]) -> str:
                n = int(match.group(1))
                return match.group(0) if 1 <= n <= max_ref else ""

            return re.sub(r"\[(\d{1,3})\]", repl, text or "")

        for field_name in sections.model_fields:
            setattr(sections, field_name, _sanitize_citations(getattr(sections, field_name)))

        title = str(raw.get("title") or f"Research Report: {agent_input.query}")
        # Also sanitize title (rare)
        title = _sanitize_citations(title).strip() or f"Research Report: {agent_input.query}"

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
