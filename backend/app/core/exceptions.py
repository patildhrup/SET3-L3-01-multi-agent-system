"""Custom exception hierarchy for the research agent backend."""


class ResearchAgentError(Exception):
    """Base exception for all research agent errors."""

    def __init__(self, message: str, *, retryable: bool = False, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.retryable = retryable
        self.details = details or {}


class LLMServiceError(ResearchAgentError):
    """Raised when Groq LLM calls fail or return invalid responses."""


class LLMRateLimitError(LLMServiceError):
    """Raised when Groq API rate limits are hit."""

    def __init__(self, message: str = "Groq API rate limit exceeded", details: dict | None = None):
        super().__init__(message, retryable=True, details=details)


class SearchServiceError(ResearchAgentError):
    """Raised when Tavily search fails."""


class SearchRateLimitError(SearchServiceError):
    """Raised when Tavily API rate limits are hit."""

    def __init__(self, message: str = "Tavily API rate limit exceeded", details: dict | None = None):
        super().__init__(message, retryable=True, details=details)


class SupabaseServiceError(ResearchAgentError):
    """Raised when Supabase database operations fail."""


class VectorStoreError(ResearchAgentError):
    """Raised when ChromaDB or embedding operations fail."""


class AgentExecutionError(ResearchAgentError):
    """Raised when an individual agent fails."""


class WorkflowTimeoutError(ResearchAgentError):
    """Raised when the LangGraph workflow exceeds its time budget."""

