"""Context engineering utilities for the multi-agent research pipeline.

Implements:
- Source/context compaction (no raw dump to LLMs)
- Per-agent selective context projection
- Map-reduce summarization over collected research
- Claim-level evidence packaging for fact checking
- Citation/reference preservation
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from app.core.config import Settings
from app.schemas.research import FindingItem, SourceItem, VerificationItem


def _clean_text(value: str | None, limit: int) -> str:
    text = re.sub(r"\s+", " ", (value or "")).strip()
    if limit > 0 and len(text) > limit:
        return text[: max(0, limit - 3)].rstrip() + "..."
    return text


def _norm_url(url: str | None) -> str:
    return (url or "").strip()


def source_ref_map(sources: list[SourceItem]) -> dict[str, dict[str, Any]]:
    """Map URL -> stable citation/reference metadata."""
    refs: dict[str, dict[str, Any]] = {}
    for idx, s in enumerate(sources, start=1):
        url = _norm_url(s.url)
        if not url or url in refs:
            continue
        refs[url] = {
            "source_id": f"S{idx}",
            "ref_index": idx,
            "title": s.title,
            "url": url,
            "domain": s.domain,
            "relevance_score": s.relevance_score,
            "credibility_score": s.credibility_score,
        }
    return refs


def compact_source_for_prompt(source: SourceItem, ref: dict[str, Any], *, content_chars: int, snippet_chars: int) -> dict[str, Any]:
    """Compact a source for LLM prompts. Never include full raw content."""
    return {
        "source_id": ref.get("source_id"),
        "ref_index": ref.get("ref_index"),
        "title": _clean_text(source.title, 160),
        "url": source.url,
        "domain": source.domain,
        "relevance_score": round(float(source.relevance_score or 0.0), 3),
        "credibility_score": round(float(source.credibility_score or 0.0), 3),
        "snippet": _clean_text(source.snippet, snippet_chars),
        "content_excerpt": _clean_text(source.content, content_chars),
    }


def select_sources_for_task(sources: list[SourceItem], *, limit: int) -> list[SourceItem]:
    ranked = sorted(
        sources,
        key=lambda s: ((s.relevance_score * 0.7) + (s.credibility_score * 0.3)),
        reverse=True,
    )
    return ranked[: max(1, limit)]


def select_sources_for_analysis(sources: list[SourceItem], *, limit: int) -> list[SourceItem]:
    # Keep a relevance/credibility blend but preserve diversity by domain.
    ranked = sorted(
        sources,
        key=lambda s: ((s.relevance_score * 0.65) + (s.credibility_score * 0.35)),
        reverse=True,
    )
    picked: list[SourceItem] = []
    seen_domains: set[str] = set()
    for src in ranked:
        domain = (src.domain or "").lower()
        if domain and domain in seen_domains and len(picked) >= limit // 2:
            continue
        picked.append(src)
        if domain:
            seen_domains.add(domain)
        if len(picked) >= limit:
            break
    # Fill if diversity filter removed too many
    if len(picked) < min(limit, len(ranked)):
        seen_urls = {s.url for s in picked}
        for src in ranked:
            if src.url in seen_urls:
                continue
            picked.append(src)
            if len(picked) >= limit:
                break
    return picked


def build_researcher_source_packet(sources: list[SourceItem], settings: Settings) -> list[dict[str, Any]]:
    refs = source_ref_map(sources)
    selected = select_sources_for_task(sources, limit=settings.CONTEXT_MAX_SOURCES_PER_TASK)
    return [
        compact_source_for_prompt(
            s,
            refs.get(s.url, {"source_id": None, "ref_index": None}),
            content_chars=min(settings.CONTEXT_MAX_SOURCE_CONTENT_CHARS, 1200),
            snippet_chars=settings.CONTEXT_MAX_SOURCE_SNIPPET_CHARS,
        )
        for s in selected
    ]


def _split_sentences(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", (text or "")).strip()
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", cleaned)
    return [p.strip() for p in parts if p.strip()]


def _pick_key_points(texts: Iterable[str], *, max_points: int = 4, max_chars: int = 220) -> list[str]:
    points: list[str] = []
    seen: set[str] = set()
    for text in texts:
        for sent in _split_sentences(text):
            norm = re.sub(r"[^a-z0-9]+", " ", sent.lower()).strip()
            if len(norm) < 20:
                continue
            key = norm[:120]
            if key in seen:
                continue
            seen.add(key)
            points.append(_clean_text(sent, max_chars))
            if len(points) >= max_points:
                return points
    # fallback to trimmed text snippets
    if not points:
        for text in texts:
            snippet = _clean_text(text, max_chars)
            if snippet:
                points.append(snippet)
            if len(points) >= max_points:
                break
    return points


def build_source_summaries(sources: list[SourceItem], settings: Settings, *, limit: int | None = None) -> list[dict[str, Any]]:
    """MAP step: compact per-source summaries with preserved source IDs/refs."""
    refs = source_ref_map(sources)
    max_sources = limit or settings.CONTEXT_MAX_SOURCES_FOR_ANALYSIS
    selected = select_sources_for_analysis(sources, limit=max_sources)
    summaries: list[dict[str, Any]] = []
    for src in selected:
        ref = refs.get(src.url, {})
        basis = [src.snippet, src.content]
        points = _pick_key_points(basis, max_points=3, max_chars=180)
        summaries.append(
            {
                "source_id": ref.get("source_id"),
                "ref_index": ref.get("ref_index"),
                "title": _clean_text(src.title, 140),
                "url": src.url,
                "domain": src.domain,
                "credibility_score": round(float(src.credibility_score or 0.0), 3),
                "relevance_score": round(float(src.relevance_score or 0.0), 3),
                "key_points": points,
            }
        )
    return summaries


def _merge_unique_strings(values: Iterable[str], *, limit: int) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = _clean_text(str(raw), 220)
        if not item:
            continue
        key = re.sub(r"[^a-z0-9]+", " ", item.lower()).strip()[:140]
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item)
        if len(out) >= limit:
            break
    return out


def build_reduced_evidence_pack(sources: list[SourceItem], settings: Settings) -> dict[str, Any]:
    """REDUCE step: aggregate source summaries into a compact evidence pack.

    If the pack is still large, apply a second reduction level over grouped summaries.
    """
    source_summaries = build_source_summaries(sources, settings)
    refs = source_ref_map(sources)

    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in source_summaries:
        domain = (item.get("domain") or "other").lower()
        grouped.setdefault(domain, []).append(item)

    grouped_summaries: list[dict[str, Any]] = []
    for domain, items in grouped.items():
        points: list[str] = []
        source_ids: list[str] = []
        urls: list[str] = []
        for it in items:
            source_ids.append(str(it.get("source_id")))
            urls.append(str(it.get("url")))
            points.extend([str(p) for p in (it.get("key_points") or [])])
        grouped_summaries.append(
            {
                "group": domain,
                "source_ids": _merge_unique_strings(source_ids, limit=8),
                "urls": _merge_unique_strings(urls, limit=8),
                "summary_points": _merge_unique_strings(points, limit=4),
            }
        )

    # Second-level reduction if still large
    max_groups = max(4, settings.CONTEXT_REDUCE_BATCH_SIZE * 2)
    reduced_groups = grouped_summaries[:max_groups]
    overflow = grouped_summaries[max_groups:]
    if overflow:
        overflow_points: list[str] = []
        overflow_ids: list[str] = []
        overflow_urls: list[str] = []
        for g in overflow:
            overflow_points.extend(g.get("summary_points") or [])
            overflow_ids.extend(g.get("source_ids") or [])
            overflow_urls.extend(g.get("urls") or [])
        reduced_groups.append(
            {
                "group": "additional_sources",
                "source_ids": _merge_unique_strings(overflow_ids, limit=10),
                "urls": _merge_unique_strings(overflow_urls, limit=10),
                "summary_points": _merge_unique_strings(overflow_points, limit=5),
            }
        )

    return {
        "source_count": len(sources),
        "selected_source_count": len(source_summaries),
        "source_summaries": source_summaries,
        "grouped_summaries": reduced_groups,
        "citation_index": [
            {
                "ref_index": v["ref_index"],
                "source_id": v["source_id"],
                "title": _clean_text(str(v["title"]), 120),
                "url": v["url"],
                "domain": v["domain"],
            }
            for _, v in sorted(refs.items(), key=lambda kv: kv[1]["ref_index"])
        ][: settings.CONTEXT_MAX_CLAIMS_FOR_REPORT],
    }


def build_findings_packet(findings: list[FindingItem], *, limit: int) -> list[dict[str, Any]]:
    selected = findings[: max(1, limit)]
    packet: list[dict[str, Any]] = []
    for i, f in enumerate(selected, start=1):
        packet.append(
            {
                "finding_id": f"F{i}",
                "title": _clean_text(f.title, 160),
                "summary": _clean_text(f.summary, 420),
                "category": f.category,
                "confidence": round(float(f.confidence or 0.0), 3),
                "evidence_urls": list(dict.fromkeys([_norm_url(u) for u in (f.evidence_urls or []) if _norm_url(u)]))[:5],
            }
        )
    return packet


def build_verification_evidence_packet(
    *,
    claim: str,
    findings: list[FindingItem],
    sources: list[SourceItem],
    settings: Settings,
) -> dict[str, Any]:
    """Build a minimal per-claim evidence bundle for fact checking."""
    refs = source_ref_map(sources)
    claim_norm = re.sub(r"[^a-z0-9]+", " ", claim.lower()).strip()
    claim_terms = {t for t in claim_norm.split() if len(t) > 3}

    # Candidate source scoring by lexical overlap + credibility/relevance
    scored: list[tuple[float, SourceItem]] = []
    for src in sources:
        hay = f"{src.title} {src.snippet} {src.content[:1200]}".lower()
        overlap = sum(1 for t in claim_terms if t in hay)
        score = overlap * 2.0 + (src.relevance_score * 0.7) + (src.credibility_score * 0.6)
        if overlap > 0:
            scored.append((score, src))
    scored.sort(key=lambda x: x[0], reverse=True)
    candidate_sources = [s for _, s in scored[: settings.CONTEXT_MAX_EVIDENCE_PER_CLAIM]]

    # Fallback to top-ranked sources if no lexical match
    if not candidate_sources:
        candidate_sources = select_sources_for_analysis(sources, limit=settings.CONTEXT_MAX_EVIDENCE_PER_CLAIM)

    related_findings: list[dict[str, Any]] = []
    for idx, f in enumerate(findings, start=1):
        text = f"{f.title} {f.summary}".lower()
        overlap = sum(1 for t in claim_terms if t in text)
        if overlap > 0:
            related_findings.append(
                {
                    "finding_id": f"F{idx}",
                    "title": _clean_text(f.title, 120),
                    "summary": _clean_text(f.summary, 260),
                    "evidence_urls": list(dict.fromkeys(f.evidence_urls or []))[:3],
                }
            )
        if len(related_findings) >= 2:
            break

    return {
        "claim": _clean_text(claim, 300),
        "related_findings": related_findings,
        "evidence_sources": [
            compact_source_for_prompt(
                s,
                refs.get(s.url, {}),
                content_chars=min(700, settings.CONTEXT_MAX_SOURCE_CONTENT_CHARS),
                snippet_chars=min(260, settings.CONTEXT_MAX_SOURCE_SNIPPET_CHARS),
            )
            for s in candidate_sources
        ],
    }


def build_report_context(
    *,
    query: str,
    objective: str,
    methodology: str,
    findings: list[FindingItem],
    verifications: list[VerificationItem],
    sources: list[SourceItem],
    settings: Settings,
    trends: list[str] | None = None,
    advantages: list[str] | None = None,
    disadvantages: list[str] | None = None,
    conflicts: list[str] | None = None,
    research_gaps: list[str] | None = None,
) -> dict[str, Any]:
    """Selective context for report writer: verified analysis + citations only (no raw dump)."""
    refs = source_ref_map(sources)
    findings_packet = build_findings_packet(findings, limit=min(12, settings.CONTEXT_MAX_CLAIMS_FOR_REPORT))

    # Prioritize verified/contradicted claims, then partial/unverified
    priority = {
        "Verified": 0,
        "Contradicted": 1,
        "Partially Verified": 2,
        "Unverified": 3,
    }
    sorted_verifications = sorted(verifications, key=lambda v: (priority.get(v.status.value, 9), -float(v.confidence or 0.0)))
    verifications_packet = []
    for v in sorted_verifications[: settings.CONTEXT_MAX_CLAIMS_FOR_REPORT]:
        verifications_packet.append(
            {
                "claim": _clean_text(v.claim, 260),
                "status": v.status.value,
                "confidence": round(float(v.confidence or 0.0), 3),
                "evidence_summary": _clean_text(v.evidence_summary, 320),
                "source_urls": list(dict.fromkeys([_norm_url(u) for u in (v.source_urls or []) if _norm_url(u)]))[:3],
                "contradiction_notes": _clean_text(v.contradiction_notes, 220) if v.contradiction_notes else None,
            }
        )

    citation_index = [
        {
            "ref_index": meta["ref_index"],
            "source_id": meta["source_id"],
            "title": _clean_text(str(meta["title"]), 120),
            "url": meta["url"],
            "domain": meta["domain"],
        }
        for meta in sorted(refs.values(), key=lambda m: m["ref_index"])
    ]

    return {
        "query": _clean_text(query, 300),
        "objective": _clean_text(objective, 500),
        "methodology": _clean_text(methodology, 500),
        "analysis_summary": {
            "trends": _merge_unique_strings(trends or [], limit=8),
            "advantages": _merge_unique_strings(advantages or [], limit=8),
            "disadvantages": _merge_unique_strings(disadvantages or [], limit=8),
            "conflicts": _merge_unique_strings(conflicts or [], limit=8),
            "research_gaps": _merge_unique_strings(research_gaps or [], limit=8),
        },
        "key_findings": findings_packet,
        "verified_claims": [v for v in verifications_packet if v["status"] == "Verified"],
        "contradicted_or_limited_claims": [v for v in verifications_packet if v["status"] != "Verified"],
        "citation_index": citation_index,
        "citation_count": len(citation_index),
    }
