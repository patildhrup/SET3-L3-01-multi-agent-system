"""Unit tests for all 5 specialized agents."""

import pytest

from app.agents import (
    AnalysisAgent,
    FactCheckerAgent,
    OrchestratorAgent,
    ReportGeneratorAgent,
    ResearchAgent,
)
from app.schemas.agent import (
    AnalystInput,
    FactCheckerInput,
    OrchestratorInput,
    ResearcherInput,
)
from app.schemas.report import ReportGeneratorInput
from app.schemas.research import FindingItem, ResearchSubTask, SourceItem, VerificationItem, VerificationStatus
from tests.conftest import FakeLLMService


class FakeSearchService:
    async def search(self, query: str, **kwargs):
        return [
            SourceItem(
                title="LangGraph Docs",
                url="https://langchain-ai.github.io/langgraph/",
                domain="langchain-ai.github.io",
                snippet="LangGraph enables stateful multi-agent workflows.",
                content="LangGraph enables stateful multi-agent workflows with cycles and conditional edges.",
                relevance_score=0.92,
                credibility_score=0.85,
            )
        ]


class FakeVectorService:
    def __init__(self):
        self.ingested = []

    def ingest_sources(self, session_id: str, sources: list[SourceItem]) -> int:
        self.ingested.extend(sources)
        return len(sources)


@pytest.mark.asyncio
async def test_orchestrator_decomposes_query(test_settings):
    llm = FakeLLMService(
        [
            {
                "objective": "Compare LangGraph and CrewAI",
                "scope": "Architecture and latency",
                "methodology": "Parallel web search and verification",
                "reasoning": "Split into architecture and benchmarks",
                "subtasks": [
                    {"title": "Architecture", "description": "Compare graph vs role", "search_queries": ["LangGraph architecture"], "priority": 1},
                    {"title": "Benchmarks", "description": "Compare latency", "search_queries": ["LangGraph latency"], "priority": 2},
                ],
            }
        ]
    )
    agent = OrchestratorAgent(llm_service=llm, settings=test_settings)
    out, tokens, _ = await agent.run(OrchestratorInput(query="Compare LangGraph vs CrewAI", max_subtasks=3))
    assert out.plan.objective == "Compare LangGraph and CrewAI"
    assert len(out.plan.subtasks) == 2
    assert tokens.total_tokens == 150


@pytest.mark.asyncio
async def test_researcher_deduplicates_and_ingests(test_settings):
    llm = FakeLLMService([{"key_extracts": ["Stateful workflows"], "summary": "Found LangGraph docs."}])
    vec = FakeVectorService()
    agent = ResearchAgent(
        llm_service=llm,
        search_service=FakeSearchService(),
        vector_service=vec,
        settings=test_settings,
    )
    out, _, _ = await agent.run(
        ResearcherInput(
            session_id="sess-1",
            query="LangGraph",
            subtask=ResearchSubTask(title="Docs", description="Read docs", search_queries=["LangGraph"]),
        )
    )
    assert len(out.sources) == 1
    assert len(vec.ingested) == 1
    assert out.sources[0].url == "https://langchain-ai.github.io/langgraph/"


@pytest.mark.asyncio
async def test_analyst_has_no_search_service_and_produces_insights(test_settings):
    llm = FakeLLMService(
        [
            {
                "executive_overview": "Strong adoption of stateful graphs.",
                "findings": [
                    {
                        "category": "finding",
                        "title": "Stateful Cycles",
                        "summary": "LangGraph supports cyclic verification loops.",
                        "evidence_urls": ["https://example.com/a", "https://hallucinated.com/bad"],
                        "confidence": 0.9,
                    }
                ],
                "trends": ["Agentic workflows"],
                "advantages": ["Deterministic routing"],
                "disadvantages": ["Steeper learning curve"],
                "conflicts": [],
                "research_gaps": ["Cost benchmarks"],
            }
        ]
    )
    agent = AnalysisAgent(llm_service=llm, settings=test_settings)
    assert not hasattr(agent, "search_service")
    out, _, _ = await agent.run(
        AnalystInput(
            query="LangGraph",
            objective="Analyze LangGraph",
            sources=[SourceItem(title="A", url="https://example.com/a", snippet="Supports cycles")],
        )
    )
    assert len(out.findings) == 1
    # Hallucinated URL filtered out
    assert out.findings[0].evidence_urls == ["https://example.com/a"]


@pytest.mark.asyncio
async def test_fact_checker_never_verifies_without_evidence(test_settings):
    llm = FakeLLMService(
        [
            {
                "verifications": [
                    {
                        "claim": "Claim without URL",
                        "status": "Verified",
                        "confidence": 0.9,
                        "evidence_summary": "",
                        "source_urls": [],
                    },
                    {
                        "claim": "Claim with valid URL",
                        "status": "Verified",
                        "confidence": 0.95,
                        "evidence_summary": "Directly stated in source.",
                        "source_urls": ["https://example.com/a"],
                    },
                ],
                "overall_confidence": 0.8,
                "needs_additional_research": False,
            }
        ]
    )
    agent = FactCheckerAgent(llm_service=llm, settings=test_settings)
    out, _, _ = await agent.run(
        FactCheckerInput(
            query="Test",
            findings=[FindingItem(title="F1", summary="S1", evidence_urls=["https://example.com/a"])],
            sources=[SourceItem(title="A", url="https://example.com/a", snippet="Evidence")],
        )
    )
    assert out.verifications[0].status == VerificationStatus.UNVERIFIED
    assert out.verifications[1].status == VerificationStatus.VERIFIED


@pytest.mark.asyncio
async def test_report_generator_creates_all_11_sections(test_settings):
    llm = FakeLLMService(
        [
            {
                "title": "LangGraph Research Report",
                "sections": {
                    "executive_summary": "Exec summary",
                    "research_objective": "Objective",
                    "research_methodology": "Methodology",
                    "key_findings": "Findings",
                    "detailed_analysis": "Analysis",
                    "industry_trends": "Trends",
                    "advantages_and_disadvantages": "Pros and Cons",
                    "verified_facts": "Verified facts",
                    "contradictions_and_limitations": "Limitations",
                    "conclusion": "Conclusion",
                    "references_and_citations": "[1] Example",
                },
            }
        ]
    )
    agent = ReportGeneratorAgent(llm_service=llm, settings=test_settings)
    out, _, _ = await agent.run(
        ReportGeneratorInput(
            session_id="sess-1",
            query="LangGraph",
            objective="Analyze LangGraph",
            methodology="Multi-agent",
            sources=[SourceItem(title="Example", url="https://example.com")],
            verifications=[VerificationItem(claim="C1", status=VerificationStatus.VERIFIED, source_urls=["https://example.com"])],
        )
    )
    for i in range(1, 12):
        assert f"## {i}." in out.markdown_content
    assert out.verified_claims_count == 1

