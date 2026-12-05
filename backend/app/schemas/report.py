"""Pydantic schemas for research reports and exports."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.schemas.research import FindingItem, SourceItem, VerificationItem


class CitationItem(BaseModel):
    index: int
    title: str
    url: str
    domain: str = ""
    relevance_score: float = 0.0


class ReportSections(BaseModel):
    executive_summary: str = ""
    research_objective: str = ""
    research_methodology: str = ""
    key_findings: str = ""
    detailed_analysis: str = ""
    industry_trends: str = ""
    advantages_and_disadvantages: str = ""
    verified_facts: str = ""
    contradictions_and_limitations: str = ""
    conclusion: str = ""
    references_and_citations: str = ""


class ReportGeneratorInput(BaseModel):
    session_id: str
    query: str
    objective: str
    methodology: str
    sources: list[SourceItem] = Field(default_factory=list)
    findings: list[FindingItem] = Field(default_factory=list)
    verifications: list[VerificationItem] = Field(default_factory=list)
    trends: list[str] = Field(default_factory=list)
    advantages: list[str] = Field(default_factory=list)
    disadvantages: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    research_gaps: list[str] = Field(default_factory=list)


class ReportGeneratorOutput(BaseModel):
    title: str
    executive_summary: str
    sections: ReportSections
    markdown_content: str
    citations: list[CitationItem] = Field(default_factory=list)
    verified_claims_count: int = 0
    total_claims_count: int = 0


class ReportResponse(BaseModel):
    id: str
    session_id: str
    title: str
    executive_summary: str
    markdown_content: str
    sections: dict[str, Any] = Field(default_factory=dict)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    verified_claims_count: int = 0
    total_claims_count: int = 0
    duration_ms: Optional[int] = None
    created_at: Optional[datetime] = None


class ReportListItem(BaseModel):
    id: str
    session_id: str
    title: str
    executive_summary: str
    verified_claims_count: int = 0
    total_claims_count: int = 0
    duration_ms: Optional[int] = None
    created_at: Optional[datetime] = None

