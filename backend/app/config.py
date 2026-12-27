"""Application configuration powered by Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings loaded from `.env` and OS environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = Field(default="development")
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)
    log_level: str = Field(default="INFO")
    cors_origins: str = Field(
        default=(
            "http://localhost:4200,http://localhost:8080,http://localhost,"
            "https://scopepilot-studio.cloud.run,"
            "https://scopepilot-ai-926265173466.europe-west2.run.app,"
            "https://scopepilot-ai-ydr3fvtr4q-nw.a.run.app"
        )
    )

    require_auth_for_api: bool = Field(default=False)
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_chat_per_min: int = Field(default=30, ge=5, le=600)
    rate_limit_api_per_min: int = Field(default=120, ge=20, le=2000)
    max_request_body_bytes: int = Field(default=262_144, ge=4096)

    demo_mode: bool = Field(default=True)
    llm_provider: Literal["openai", "gemini", "anthropic", "ollama", "demo"] = Field(
        default="demo"
    )
    llm_model: str = Field(default="gpt-4o-mini")
    llm_temperature: float = Field(default=0.2, ge=0.0, le=1.5)

    openai_api_key: str = Field(default="")
    gemini_api_key: str = Field(default="")
    anthropic_api_key: str = Field(default="")

    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="llama3.1:8b")

    embedding_provider: Literal["auto", "openai", "local", "hash"] = Field(default="auto")
    openai_embedding_model: str = Field(default="text-embedding-3-large")
    local_embedding_model: str = Field(default="sentence-transformers/all-mpnet-base-v2")

    database_url: str = Field(default="sqlite+aiosqlite:///./scopepilot.db")
    qdrant_url: str = Field(default="http://localhost:6333")
    qdrant_api_key: str = Field(default="")
    qdrant_collection: str = Field(default="scopepilot_blueprints")

    mcp_server_url: str = Field(default="http://localhost:8001")
    lora_model_dir: str = Field(default="ml_training/artifacts/lora_classifier")

    langfuse_public_key: str = Field(default="")
    langfuse_secret_key: str = Field(default="")
    langfuse_host: str = Field(default="https://cloud.langfuse.com")

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def langfuse_enabled(self) -> bool:
        """Return True when both Langfuse keys are configured."""
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def effective_llm_provider(self) -> str:
        """Resolve the active LLM provider accounting for DEMO_MODE and available keys."""
        if self.demo_mode or self.llm_provider == "demo":
            return "demo"
        if self.llm_provider == "openai" and not self.openai_api_key:
            return "demo"
        if self.llm_provider == "gemini" and not self.gemini_api_key:
            return "demo"
        if self.llm_provider == "anthropic" and not self.anthropic_api_key:
            return "demo"
        return self.llm_provider


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()
