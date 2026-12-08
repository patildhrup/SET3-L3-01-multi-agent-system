"""Agent 4: Fact Checker Agent - validates claims against compact, claim-specific evidence.

Context engineering:
- Builds per-claim evidence packets (selective context injection).
- Avoids sending all sources/findings in one large prompt.
- Preserves source URLs and never marks Verified without evidence.
"""

import json

from app.agents.base import BaseAgent
from app.schemas.agent import FactCheckerInput, FactCheckerOutput, TokenUsage
from app.schemas.research import VerificationItem, VerificationStatus
from app.services.context_service import build_verification_evidence_packet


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
        findings = agent_input.findings[: self.settings.CONTEXT_MAX_FINDINGS_FOR_VERIFICATION]

        # Extract claims (compact) from findings first; LLM can refine, but we keep deterministic fallback.
        claim_candidates: list[str] = []
        for f in findings:
            claim_candidates.append(f.summary.strip() or f.title.strip())
        # Dedupe while preserving order
        seen = set()
        claims: list[str] = []
        for c in claim_candidates:
            norm = " ".join(c.lower().split())
            if not norm or norm in seen:
                continue
            seen.add(norm)
            claims.append(c[:300])
            if len(claims) >= 10:
                break

        if not claims and agent_input.query:
            claims = [f"The collected evidence answers the query: {agent_input.query}"]

        per_claim_packets = [
            build_verification_evidence_packet(
                claim=claim,
                findings=findings,
                sources=agent_input.sources,
                settings=self.settings,
            )
            for claim in claims
        ]

        user_prompt = json.dumps(
            {
                "query": agent_input.query,
                "claims_to_verify": per_claim_packets,
                "instructions": (
                    "Verify each claim using only its evidence_sources and related_findings. "
                    "Do not invent URLs. Mark Verified only when evidence is explicit and source_urls are present."
                ),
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
            if status in (VerificationStatus.UNVERIFIED, VerificationStatus.CONTRADICTED, VerificationStatus.PARTIALLY_VERIFIED):
                needs_more = True

            verifications.append(
                VerificationItem(
                    session_id=session_id,
                    claim=claim[:500],
                    status=status,
                    confidence=max(0.0, min(1.0, float(item.get("confidence") or 0.0))),
                    evidence_summary=evidence_summary[:800],
                    source_urls=source_urls[:5],
                    contradiction_notes=(str(item.get("contradiction_notes"))[:500] if item.get("contradiction_notes") else None),
                    needs_additional_research=needs_more,
                )
            )

        # Fallback if model returned nothing usable
        if not verifications:
            for claim in claims:
                verifications.append(
                    VerificationItem(
                        session_id=session_id,
                        claim=claim,
                        status=VerificationStatus.UNVERIFIED,
                        confidence=0.0,
                        evidence_summary="Automatic fallback: model did not return a valid verification entry.",
                        source_urls=[],
                        contradiction_notes=None,
                        needs_additional_research=True,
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
            follow_up_queries=[str(q) for q in (raw.get("follow_up_queries") or []) if str(q).strip()][:5],
            summary=str(raw.get("summary") or f"Verified {verified_count}/{len(verifications)} claims."),
        )
        return output, tokens, duration_ms
