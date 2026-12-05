"""Agent 4: Fact Checker Agent - validates claims against source evidence and vector context."""

import json

from app.agents.base import BaseAgent
from app.schemas.agent import FactCheckerInput, FactCheckerOutput, TokenUsage
from app.schemas.research import VerificationItem, VerificationStatus


class FactCheckerAgent(BaseAgent):
    agent_name = "fact_checker"
    prompt_filename = "fact_checker.txt"

    async def run(
        self,
        agent_input: FactCheckerInput,
        *,
        session_id: str | None = None,
    ) -> tuple[FactCheckerOutput, TokenUsage, int]:
        valid_urls = {s.url for s in agent_input.sources}

        user_prompt = json.dumps(
            {
                "query": agent_input.query,
                "findings": [
                    {
                        "title": f.title,
                        "summary": f.summary,
                        "evidence_urls": f.evidence_urls,
                    }
                    for f in agent_input.findings[:12]
                ],
                "sources": [
                    {
                        "title": s.title,
                        "url": s.url,
                        "credibility_score": s.credibility_score,
                        "snippet": s.snippet,
                    }
                    for s in agent_input.sources[:15]
                ],
                "retrieved_vector_context": agent_input.retrieved_context[:10],
            },
            ensure_ascii=False,
        )

        raw, tokens, duration_ms = await self.invoke_llm(user_prompt, session_id=session_id)

        verifications: list[VerificationItem] = []
        for item in raw.get("verifications") or []:
            if not isinstance(item, dict):
                continue
            claim = str(item.get("claim") or "").strip()
            if not claim:
                continue

            raw_status = str(item.get("status") or "Unverified")
            try:
                status = VerificationStatus(raw_status)
            except ValueError:
                status = VerificationStatus.UNVERIFIED

            source_urls = [str(u) for u in (item.get("source_urls") or []) if str(u) in valid_urls]
            evidence_summary = str(item.get("evidence_summary") or "").strip()

            # Hard guardrail: Never mark a claim Verified without supporting evidence & source URL.
            if status == VerificationStatus.VERIFIED and (not source_urls or not evidence_summary):
                status = VerificationStatus.UNVERIFIED

            needs_more = bool(item.get("needs_additional_research", False))
            if status in (VerificationStatus.UNVERIFIED, VerificationStatus.CONTRADICTED):
                needs_more = True

            verifications.append(
                VerificationItem(
                    session_id=session_id,
                    claim=claim,
                    status=status,
                    confidence=max(0.0, min(1.0, float(item.get("confidence") or 0.0))),
                    evidence_summary=evidence_summary,
                    source_urls=source_urls,
                    contradiction_notes=item.get("contradiction_notes"),
                    needs_additional_research=needs_more,
                )
            )

        verified_count = sum(1 for v in verifications if v.status == VerificationStatus.VERIFIED)
        overall_conf = float(raw.get("overall_confidence") or (verified_count / len(verifications) if verifications else 0.0))
        needs_research = bool(raw.get("needs_additional_research", False)) or any(
            v.needs_additional_research for v in verifications
        )

        output = FactCheckerOutput(
            verifications=verifications,
            overall_confidence=max(0.0, min(1.0, overall_conf)),
            needs_additional_research=needs_research,
            follow_up_queries=[str(q) for q in (raw.get("follow_up_queries") or []) if str(q).strip()],
            summary=str(raw.get("summary") or f"Verified {verified_count}/{len(verifications)} claims."),
        )
        return output, tokens, duration_ms

