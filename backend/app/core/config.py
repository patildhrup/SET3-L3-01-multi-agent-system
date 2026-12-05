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

    # AI / LLM (OpenRouter)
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

    # CORS
    CORS_ORIGINS: str = Field(default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000")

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

