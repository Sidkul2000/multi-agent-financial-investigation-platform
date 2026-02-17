"""
Application settings using Pydantic Settings.

Loads configuration from environment variables with validation.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # =========================================================================
    # LLM Provider Configuration
    # Supported providers: gemini | openai | groq
    # =========================================================================
    llm_provider: str = Field(
        default="gemini",
        description="LLM provider: gemini, openai, or groq",
    )
    llm_model: str = Field(
        default="gemini-2.0-flash",
        description=(
            "Model name for the chosen provider. "
            "gemini: gemini-2.0-flash / gemini-2.0-flash-lite / gemini-1.5-flash-8b | "
            "openai: gpt-4o-mini / gpt-4o | "
            "groq:  llama-3.3-70b-versatile / mixtral-8x7b-32768"
        ),
    )
    llm_max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Max retries for rate-limit / transient LLM errors",
    )
    llm_temperature_decision: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Temperature for decision-making agents"
    )
    llm_temperature_explanation: float = Field(
        default=0.3, ge=0.0, le=1.0, description="Temperature for explanation generation"
    )

    # Google Gemini
    google_api_key: str = Field(default="", description="Google Gemini API key")

    # OpenAI (cheapest: gpt-4o-mini ~$0.15/1M tokens)
    openai_api_key: str = Field(default="", description="OpenAI API key")

    # Groq (free tier, very fast - llama-3.3-70b-versatile)
    groq_api_key: str = Field(default="", description="Groq API key")

    # =========================================================================
    # Database Configuration
    # =========================================================================
    # Primary DB URL - defaults to SQLite (no Docker needed)
    database_url: str = Field(
        default="sqlite:///./data/investigations.db",
        description="Database URL. Use sqlite:///./data/investigations.db for local dev.",
    )

    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5434, ge=1, le=65535)
    postgres_user: str = Field(default="investigator")
    postgres_password: str = Field(default="secure_password_change_in_production")
    postgres_db: str = Field(default="investigations")

    redis_host: str = Field(default="localhost")
    redis_port: int = Field(default=6379, ge=1, le=65535)
    redis_db: int = Field(default=0, ge=0)
    redis_password: str | None = Field(default=None)

    # =========================================================================
    # Vector Database Configuration
    # =========================================================================
    vector_db_type: Literal["faiss", "chroma"] = Field(default="faiss")
    vector_db_path: Path = Field(default=Path("./data/indices/policy_index"))
    embedding_model: str = Field(default="BAAI/bge-small-en-v1.5")
    embedding_dimension: int = Field(default=384, ge=1)

    # =========================================================================
    # Observability Configuration
    # =========================================================================
    langfuse_public_key: str = Field(default="")
    langfuse_secret_key: str = Field(default="")
    langfuse_host: str = Field(default="http://localhost:3000")

    jaeger_endpoint: str = Field(default="http://localhost:14268/api/traces")
    otel_service_name: str = Field(default="financial-investigation")
    otel_exporter_otlp_endpoint: str = Field(default="http://localhost:4317")

    prometheus_port: int = Field(default=8001, ge=1, le=65535)

    # =========================================================================
    # External APIs
    # =========================================================================
    fred_api_key: str = Field(default="")

    # =========================================================================
    # n8n Workflow Configuration
    # =========================================================================
    n8n_webhook_url: str = Field(default="http://localhost:5678/webhook/investigate")
    n8n_api_key: str = Field(default="")

    # =========================================================================
    # Safety & Guardrails Configuration
    # =========================================================================
    confidence_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    max_agent_retries: int = Field(default=2, ge=0, le=5)
    tool_execution_timeout: int = Field(default=30, ge=1)

    # =========================================================================
    # Application Configuration
    # =========================================================================
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_reload: bool = Field(default=True)
    api_workers: int = Field(default=4, ge=1)

    cors_origins: str = Field(
        default="http://localhost:3000,http://localhost:5173,http://localhost:5678,http://localhost:8000"
    )
    cors_allow_credentials: bool = Field(default=True)

    environment: Literal["development", "staging", "production"] = Field(default="development")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")
    log_format: Literal["json", "text"] = Field(default="json")

    # =========================================================================
    # Data Configuration
    # =========================================================================
    data_dir: Path = Field(default=Path("./data"))
    raw_data_dir: Path = Field(default=Path("./data/raw"))
    processed_data_dir: Path = Field(default=Path("./data/processed"))
    policies_dir: Path = Field(default=Path("./data/policies"))
    indices_dir: Path = Field(default=Path("./data/indices"))

    traces_dir: Path = Field(default=Path("./traces"))
    trace_retention_days: int = Field(default=90, ge=1)

    # =========================================================================
    # Memory & Caching Configuration
    # =========================================================================
    investigation_state_ttl: int = Field(default=86400)  # 24 hours
    tool_result_cache_ttl: int = Field(default=3600)  # 1 hour
    rag_result_cache_ttl: int = Field(default=86400)  # 24 hours

    memory_consolidation_schedule: str = Field(default="0 * * * *")  # Every hour

    # =========================================================================
    # Performance Configuration
    # =========================================================================
    postgres_pool_size: int = Field(default=20, ge=1)
    postgres_max_overflow: int = Field(default=10, ge=0)
    redis_connection_pool_size: int = Field(default=50, ge=1)

    rate_limit_per_minute: int = Field(default=60, ge=1)
    rate_limit_burst: int = Field(default=10, ge=1)

    # =========================================================================
    # Security Configuration
    # =========================================================================
    api_key: str = Field(default="")
    jwt_secret: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30, ge=1)

    # =========================================================================
    # Testing Configuration
    # =========================================================================
    test_postgres_uri: str = Field(
        default="postgresql://investigator:test_password@localhost:5432/investigations_test"
    )
    test_redis_uri: str = Field(default="redis://localhost:6379/1")

    # =========================================================================
    # Development Tools
    # =========================================================================
    debug: bool = Field(default=False)
    enable_profiling: bool = Field(default=False)
    enable_sql_echo: bool = Field(default=False)

    # =========================================================================
    # Feature Flags
    # =========================================================================
    enable_fred_tool: bool = Field(default=True)
    enable_merchant_tool: bool = Field(default=True)
    enable_background_consolidation: bool = Field(default=True)
    enable_automatic_alerts: bool = Field(default=True)

    # =========================================================================
    # Computed Properties
    # =========================================================================
    @property
    def postgres_uri(self) -> str:
        """Construct PostgreSQL connection URI."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def async_postgres_uri(self) -> str:
        """Construct async PostgreSQL connection URI."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_uri(self) -> str:
        """Construct Redis connection URI."""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development."""
        return self.environment == "development"

    # =========================================================================
    # Computed Properties (continued)
    # =========================================================================
    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins as list."""
        if isinstance(self.cors_origins, list):
            return self.cors_origins
        return [origin.strip() for origin in self.cors_origins.split(",")]

    # =========================================================================
    # Validators
    # =========================================================================

    def model_post_init_validate(self) -> None:
        """Validate that the API key for the active provider is set."""
        provider = self.llm_provider.lower()
        if provider == "gemini" and not self.google_api_key:
            raise ValueError(
                "GOOGLE_API_KEY must be set when LLM_PROVIDER=gemini. "
                "Get your key at https://makersuite.google.com/app/apikey"
            )
        if provider == "openai" and not self.openai_api_key:
            raise ValueError(
                "OPENAI_API_KEY must be set when LLM_PROVIDER=openai. "
                "Get your key at https://platform.openai.com/api-keys"
            )
        if provider == "groq" and not self.groq_api_key:
            raise ValueError(
                "GROQ_API_KEY must be set when LLM_PROVIDER=groq. "
                "Get your free key at https://console.groq.com"
            )

    def model_post_init(self, __context) -> None:
        """Create directories and validate provider config after initialization."""
        # Create data directories if they don't exist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.raw_data_dir.mkdir(parents=True, exist_ok=True)
        self.processed_data_dir.mkdir(parents=True, exist_ok=True)
        self.policies_dir.mkdir(parents=True, exist_ok=True)
        self.indices_dir.mkdir(parents=True, exist_ok=True)
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        self.model_post_init_validate()


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()
