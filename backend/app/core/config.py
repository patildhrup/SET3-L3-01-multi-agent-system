"""Application settings loaded from existing .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = APP_DIR.parent
ENV_FILE = APP_DIR / ".env"


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "Multi-Agent AI Research Agent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # AI / LLM (NVIDIA preferred; OpenRouter/Groq-compatible fallback)
    NVIDIA_API_KEY: str = Field(default="")
    NVIDIA_MODEL: str = Field(default="meta/llama-3.1-70b-instruct")
    NVIDIA_TEMPERATURE: float = Field(default=0.2)
    NVIDIA_TIMEOUT_SECONDS: float = Field(default=60.0)
    NVIDIA_MAX_RETRIES: int = Field(default=3)

    OPENROUTER_API_KEY: str = Field(
        default="",
        validation_alias=AliasChoices("OPENROUTER_API_KEY", "GROQ_API_KEY"),
    )
    OPENROUTER_MODEL: str = Field(
        default="openai/gpt-oss-120b",
        validation_alias=AliasChoices("OPENROUTER_MODEL", "GROQ_MODEL"),
    )
    OPENROUTER_TEMPERATURE: float = Field(default=0.2)
    OPENROUTER_TIMEOUT_SECONDS: float = Field(default=60.0)
    OPENROUTER_MAX_RETRIES: int = Field(default=3)

    # Search (Tavily)
    TAVILY_API_KEY: str = Field(
        default="",
        validation_alias=AliasChoices("TAVILY_API_KEY", "tavily_key", "TAVILY_KEY"),
    )
    TAVILY_TIMEOUT_SECONDS: float = Field(default=30.0)
    TAVILY_MAX_RETRIES: int = Field(default=3)
    TAVILY_MAX_RESULTS: int = Field(default=5)

    # Embeddings (Hugging Face)
    HUGGINGFACE_API_KEY: str = Field(default="")
    HF_EMBEDDING_MODEL: str = Field(default="sentence-transformers/all-MiniLM-L6-v2")

    # Supabase PostgreSQL
    SUPABASE_URL: str = Field(default="")
    SUPABASE_KEY: str = Field(default="")
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = Field(default=None)
    SUPABASE_ANON_KEY: Optional[str] = Field(default=None)
    SUPABASE_TIMEOUT_SECONDS: float = Field(default=20.0)

    # ChromaDB
    CHROMA_PERSIST_DIRECTORY: str = Field(default=str(BACKEND_DIR / "chroma_db"))
    CHROMA_COLLECTION_NAME: str = Field(default="research_documents")

    # Workflow & Agent Limits
    MAX_WORKFLOW_ITERATIONS: int = Field(default=2)
    MAX_SUBTASKS: int = Field(default=4)
    WORKFLOW_TIMEOUT_SECONDS: float = Field(default=300.0)
    AGENT_TIMEOUT_SECONDS: float = Field(default=90.0)
    MIN_VERIFICATION_RATIO: float = Field(default=0.6)

    # Context engineering / token optimization
    CONTEXT_MAX_SOURCE_CONTENT_CHARS: int = Field(default=1800)
    CONTEXT_MAX_SOURCE_SNIPPET_CHARS: int = Field(default=450)
    CONTEXT_MAX_SOURCES_PER_TASK: int = Field(default=6)
    CONTEXT_MAX_SOURCES_FOR_ANALYSIS: int = Field(default=12)
    CONTEXT_MAX_FINDINGS_FOR_VERIFICATION: int = Field(default=12)
    CONTEXT_MAX_CLAIMS_FOR_REPORT: int = Field(default=40)
    CONTEXT_MAX_EVIDENCE_PER_CLAIM: int = Field(default=3)
    CONTEXT_MAX_PROMPT_CHARS: int = Field(default=28000)
    CONTEXT_REDUCE_BATCH_SIZE: int = Field(default=4)

    # CORS
    CORS_ORIGINS: str = Field(default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000")

    @property
    def llm_provider(self) -> str:
        if self.NVIDIA_API_KEY.strip():
            return "nvidia"
        return "openrouter"

    @property
    def llm_model_name(self) -> str:
        if self.llm_provider == "nvidia":
            return self.NVIDIA_MODEL
        return self.OPENROUTER_MODEL

    @property
    def llm_temperature(self) -> float:
        if self.llm_provider == "nvidia":
            return self.NVIDIA_TEMPERATURE
        return self.OPENROUTER_TEMPERATURE

    @property
    def llm_timeout_seconds(self) -> float:
        if self.llm_provider == "nvidia":
            return self.NVIDIA_TIMEOUT_SECONDS
        return self.OPENROUTER_TIMEOUT_SECONDS

    @property
    def llm_max_retries(self) -> int:
        if self.llm_provider == "nvidia":
            return self.NVIDIA_MAX_RETRIES
        return self.OPENROUTER_MAX_RETRIES

    @property
    def supabase_auth_key(self) -> str:
        """Prefer service role key for server-side operations, falling back to SUPABASE_KEY."""
        return (self.SUPABASE_SERVICE_ROLE_KEY or self.SUPABASE_KEY or "").strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
