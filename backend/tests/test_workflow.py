"""LangGraph workflow, conditional routing, and parallel execution tests."""

import pytest

from app.agents import (
    AnalysisAgent,
    FactCheckerAgent,
    OrchestratorAgent,
    ReportGeneratorAgent,
    ResearchAgent,
)
from app.schemas.research import SourceItem
from app.services.event_bus import EventBus
from app.services.supabase_service import SupabaseService
from app.workflows.edges import route_after_verification
from app.workflows.nodes import WorkflowNodes
from app.workflows.research_graph import run_research_workflow
from tests.conftest import FakeLLMService


def test_conditional_routing_logic():
    # Incomplete verification & iteration < max -> loop back to orchestrator
    assert (
        route_after_verification(
            {"iteration": 1, "max_iterations": 2, "verification_complete": False, "needs_additional_research": True}
        )
        == "orchestrator"
    )
    # Max iterations reached -> force report_generator to prevent infinite loop
    assert (
        route_after_verification(
            {"iteration": 2, "max_iterations": 2, "verification_complete": False, "needs_additional_research": True}
        )
        == "report_generator"
    )
    # Verification complete -> report_generator
    assert (
        route_after_verification(
            {"iteration": 1, "max_iterations": 2, "verification_complete": True, "needs_additional_research": False}
        )
        == "report_generator"
    )


class ParallelSearchStub:
    def __init__(self):
        self.queries = []

    async def search(self, query: str, **kwargs):
        self.queries.append(query)
        return [
            SourceItem(
                title=f"Source for {query}",
                url=f"https://example.com/{len(self.queries)}",
                domain="example.com",
                snippet=f"Snippet for {query}",
                content=f"Full content for {query}",
                relevance_score=0.9,
            )
        ]


class NoopVectorStub:
    def ingest_sources(self, session_id: str, sources: list[SourceItem]) -> int:
        return len(sources)

    def semantic_search(self, query: str, **kwargs):
        return [{"content": "Retrieved chunk", "metadata": {"url": "https://example.com/1"}, "similarity": 0.9}]


@pytest.mark.asyncio
async def test_full_langgraph_workflow_with_loop_and_parallel_tasks(test_settings):
    # Iteration 1: Orchestrator (2 subtasks) -> Researcher (x2 parallel) -> Analyst -> FactChecker (needs more)
    # Iteration 2: Orchestrator (1 subtask) -> Researcher -> Analyst -> FactChecker (complete) -> ReportGenerator
    llm = FakeLLMService(
        [
            # Iter 1 Orchestrator
            {
                "objective": "Investigate AI Agents",
                "subtasks": [
                    {"title": "T1", "description": "D1", "search_queries": ["q1"], "priority": 1},
                    {"title": "T2", "description": "D2", "search_queries": ["q2"], "priority": 2},
                ],
            },
            # Iter 1 Researcher x2
            {"key_extracts": ["E1"], "summary": "S1"},
            {"key_extracts": ["E2"], "summary": "S2"},
            # Iter 1 Analyst
            {
                "executive_overview": "Overview 1",
                "findings": [{"title": "F1", "summary": "Sum 1", "evidence_urls": ["https://example.com/1"]}],
                "trends": ["Trend A"],
                "advantages": ["Fast"],
                "disadvantages": ["Complex"],
                "conflicts": [],
                "research_gaps": ["Need more data"],
            },
            # Iter 1 FactChecker -> incomplete
            {
                "verifications": [
                    {
                        "claim": "Unverified claim",
                        "status": "Unverified",
                        "confidence": 0.3,
                        "evidence_summary": "",
                        "source_urls": [],
                        "needs_additional_research": True,
                    }
                ],
                "needs_additional_research": True,
                "follow_up_queries": ["q3"],
            },
            # Iter 2 Orchestrator
            {
                "objective": "Follow-up",
                "subtasks": [{"title": "T3", "description": "D3", "search_queries": ["q3"], "priority": 1}],
            },
            # Iter 2 Researcher
            {"key_extracts": ["E3"], "summary": "S3"},
            # Iter 2 Analyst
            {
                "executive_overview": "Overview 2",
                "findings": [{"title": "F2", "summary": "Sum 2", "evidence_urls": ["https://example.com/1"]}],
                "trends": ["Trend A"],
                "advantages": ["Fast"],
                "disadvantages": ["Complex"],
                "conflicts": [],
                "research_gaps": [],
            },
            # Iter 2 FactChecker -> verified
            {
                "verifications": [
                    {
                        "claim": "Verified claim",
                        "status": "Verified",
                        "confidence": 0.95,
                        "evidence_summary": "Supported by source 1",
                        "source_urls": ["https://example.com/1"],
                        "needs_additional_research": False,
                    }
                ],
                "needs_additional_research": False,
            },
            # Report Generator
            {
                "title": "Final AI Agents Report",
                "sections": {"executive_summary": "Done", "conclusion": "Complete"},
            },
        ]
    )

    test_settings.SUPABASE_URL = ""
    test_settings.SUPABASE_KEY = ""
    bus = EventBus()
    vec = NoopVectorStub()
    search = ParallelSearchStub()

    nodes = WorkflowNodes(
        settings=test_settings,
        orchestrator=OrchestratorAgent(llm_service=llm, settings=test_settings),
        researcher=ResearchAgent(llm_service=llm, search_service=search, vector_service=vec, settings=test_settings),
        analyst=AnalysisAgent(llm_service=llm, settings=test_settings),
        fact_checker=FactCheckerAgent(llm_service=llm, settings=test_settings),
        report_generator=ReportGeneratorAgent(llm_service=llm, settings=test_settings),
        supabase=SupabaseService(test_settings),
        vector_service=vec,
        event_bus=bus,
    )

    final_state = await run_research_workflow(
        session_id="wf-test-1",
        query="Investigate AI Agents",
        max_iterations=2,
        max_subtasks=3,
        nodes=nodes,
        settings=test_settings,
        supabase=SupabaseService(test_settings),
        event_bus=bus,
    )

    assert final_state["iteration"] == 2
    assert final_state["completed_tasks"] == 3
    assert final_state["report"]["title"] == "Final AI Agents Report"
    assert len(bus.get_history("wf-test-1")) >= 6

