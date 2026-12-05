"""Pydantic schemas for agent inputs, outputs, execution tracking, and SSE events."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.schemas.research import FindingItem, ResearchPlan, ResearchSubTask, SourceItem, VerificationItem


class AgentName(str, Enum):
    ORCHESTRATOR = "orchestrator"
    RESEARCHER = "researcher"
    ANALYST = "analyst"
    FACT_CHECKER = "fact_checker"
    REPORT_GENERATOR = "report_generator"


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class AgentExecutionRecord(BaseModel):
    id: Optional[str] = None
    session_id: str
    agent_name: str
    task_description: Optional[str] = None
    status: str = "running"
    iteration: int = 1
    retry_count: int = 0
    input_summary: dict[str, Any] = Field(default_factory=dict)
    output_summary: dict[str, Any] = Field(default_factory=dict)
    tokens_used: int = 0
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class AgentEvent(BaseModel):
    """Structured SSE event payload for real-time agent monitoring."""

    event_type: str  # session_started, agent_started, agent_completed, agent_retrying, agent_error, progress_update, report_ready, session_completed, session_failed
    session_id: str
    agent_name: Optional[str] = None
    status: str
    task_description: Optional[str] = None
    progress: int = Field(default=0, ge=0, le=100)
    iteration: int = 1
    retry_count: int = 0
    completed_tasks: int = 0
    total_tasks: int = 0
    duration_ms: Optional[int] = None
    tokens_used: int = 0
    output_summary: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None
    timestamp: str


# --- Agent Input / Output Schemas ---


class OrchestratorInput(BaseModel):
    query: str
    iteration: int = 1
    max_subtasks: int = 4
    existing_findings_summary: str = ""
    verification_gaps: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)


class OrchestratorOutput(BaseModel):
    plan: ResearchPlan
    reasoning: str = ""
    additional_queries_needed: bool = False


class ResearcherInput(BaseModel):
    session_id: str
    query: str
    subtask: ResearchSubTask
    existing_urls: list[str] = Field(default_factory=list)


class ResearcherOutput(BaseModel):
    subtask_title: str
    search_queries: list[str] = Field(default_factory=list)
    sources: list[SourceItem] = Field(default_factory=list)
    key_extracts: list[str] = Field(default_factory=list)
    summary: str = ""


class AnalystInput(BaseModel):
    query: str
    objective: str
    sources: list[SourceItem] = Field(default_factory=list)
    previous_findings: list[FindingItem] = Field(default_factory=list)


class AnalystOutput(BaseModel):
    executive_overview: str = ""
    findings: list[FindingItem] = Field(default_factory=list)
    trends: list[str] = Field(default_factory=list)
    advantages: list[str] = Field(default_factory=list)
    disadvantages: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    research_gaps: list[str] = Field(default_factory=list)


class FactCheckerInput(BaseModel):
    query: str
    findings: list[FindingItem] = Field(default_factory=list)
    sources: list[SourceItem] = Field(default_factory=list)
    retrieved_context: list[dict[str, Any]] = Field(default_factory=list)


class FactCheckerOutput(BaseModel):
    verifications: list[VerificationItem] = Field(default_factory=list)
    overall_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    needs_additional_research: bool = False
    follow_up_queries: list[str] = Field(default_factory=list)
    summary: str = ""

