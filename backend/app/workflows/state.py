"""Typed shared state for the LangGraph research workflow."""

from typing import Any, Optional, TypedDict


class ResearchState(TypedDict, total=False):
    session_id: str
    query: str
    iteration: int
    max_iterations: int
    max_subtasks: int
    plan: dict[str, Any]
    subtasks: list[dict[str, Any]]
    # Compacted source records (no full raw content dumps)
    sources: list[dict[str, Any]]
    # Per-subtask MAP summaries from researcher agents (structured, citation-preserving)
    source_summaries: list[dict[str, Any]]
    # Reduced/aggregated evidence pack for downstream agents
    evidence_pack: dict[str, Any]
    findings: list[dict[str, Any]]
    trends: list[str]
    advantages: list[str]
    disadvantages: list[str]
    conflicts: list[str]
    research_gaps: list[str]
    verifications: list[dict[str, Any]]
    verification_complete: bool
    needs_additional_research: bool
    follow_up_queries: list[str]
    report: Optional[dict[str, Any]]
    total_tokens: int
    completed_tasks: int
    total_tasks: int
    errors: list[str]
