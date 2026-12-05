"""Pydantic schemas for research sessions, tasks, sources, findings, and verification."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class SessionStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class VerificationStatus(str, Enum):
    VERIFIED = "Verified"
    PARTIALLY_VERIFIED = "Partially Verified"
    UNVERIFIED = "Unverified"
    CONTRADICTED = "Contradicted"


class StartResearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=2000, description="The user's research question or topic.")
    max_iterations: int = Field(default=2, ge=1, le=5, description="Maximum verification/research refinement cycles.")
    max_subtasks: int = Field(default=4, ge=1, le=8, description="Maximum parallel research subtasks.")

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Research query must be at least 3 characters.")
        return cleaned


class StartResearchResponse(BaseModel):
    session_id: str
    status: SessionStatus
    query: str
    message: str


class ResearchSubTask(BaseModel):
    id: Optional[str] = None
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    search_queries: list[str] = Field(default_factory=list)
    priority: int = Field(default=1, ge=1, le=5)
    status: str = Field(default="pending")
    result_summary: Optional[str] = None
    duration_ms: Optional[int] = None


class ResearchPlan(BaseModel):
    objective: str
    scope: str = ""
    methodology: str = ""
    subtasks: list[ResearchSubTask] = Field(default_factory=list)
    gaps_to_address: list[str] = Field(default_factory=list)


class SourceItem(BaseModel):
    id: Optional[str] = None
    session_id: Optional[str] = None
    task_id: Optional[str] = None
    title: str
    url: str
    domain: str = ""
    snippet: str = ""
    content: str = ""
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    credibility_score: float = Field(default=0.5, ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class FindingItem(BaseModel):
    id: Optional[str] = None
    session_id: Optional[str] = None
    category: str = Field(default="finding")  # finding, trend, advantage, disadvantage, conflict, gap, insight
    title: str
    summary: str
    evidence_urls: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class VerificationItem(BaseModel):
    id: Optional[str] = None
    session_id: Optional[str] = None
    claim: str
    status: VerificationStatus
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence_summary: str = ""
    source_urls: list[str] = Field(default_factory=list)
    contradiction_notes: Optional[str] = None
    needs_additional_research: bool = False


class SessionStatusResponse(BaseModel):
    session_id: str
    query: str
    status: SessionStatus
    current_agent: Optional[str] = None
    progress: int = Field(default=0, ge=0, le=100)
    iteration_count: int = 0
    max_iterations: int = 2
    total_tokens: int = 0
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class SessionDetailResponse(SessionStatusResponse):
    research_plan: dict[str, Any] = Field(default_factory=dict)
    tasks: list[ResearchSubTask] = Field(default_factory=list)
    sources_count: int = 0
    findings_count: int = 0
    verification_count: int = 0
    has_report: bool = False

