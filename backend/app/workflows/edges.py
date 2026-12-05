"""Conditional routing logic for the LangGraph research workflow."""

from typing import Literal

from app.workflows.state import ResearchState


def route_after_verification(state: ResearchState) -> Literal["orchestrator", "report_generator"]:
    """Route back to orchestrator for additional research or proceed to report generation.

    Prevents infinite loops by enforcing max_iterations.
    """
    iteration = int(state.get("iteration", 1))
    max_iterations = int(state.get("max_iterations", 2))

    if iteration >= max_iterations:
        return "report_generator"

    verification_complete = bool(state.get("verification_complete", False))
    needs_additional_research = bool(state.get("needs_additional_research", False))

    if verification_complete and not needs_additional_research:
        return "report_generator"

    return "orchestrator"

