"""Application configuration using pydantic-settings."""

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Service config
    AI_SERVICE_API_KEY: str = "internal-dev-key"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # ML Models
    MODEL_NAME: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384

    # Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-pro"

    # File upload limits
    MAX_UPLOAD_SIZE_MB: int = 10

    # CORS
    # Comma-separated list of allowed origins.
    # Example: "http://localhost:3000,https://app.resumeiq.io"
    # Set to "*" only in development; never in production.
    ALLOWED_ORIGINS: str = (
        "http://localhost:3000,http://localhost:8080,"
        "http://localhost:5173,http://127.0.0.1:5173"
    )

    # Executor
    # Number of threads in the shared ThreadPoolExecutor used for CPU-bound
    # synchronous work (PDF extraction, NLP inference, ATS scoring).
    EXECUTOR_MAX_WORKERS: int = 4

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in valid_levels:
            raise ValueError(f"Invalid LOG_LEVEL '{v}'. Must be one of {valid_levels}")
        return upper

    @field_validator("MAX_UPLOAD_SIZE_MB")
    @classmethod
    def validate_max_upload_size(cls, v: int) -> int:
        if v <= 0 or v > 100:
            raise ValueError("MAX_UPLOAD_SIZE_MB must be between 1 and 100 MB.")
        return v

    @field_validator("ALLOWED_ORIGINS")
    @classmethod
    def validate_allowed_origins(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("ALLOWED_ORIGINS cannot be empty.")
        return v.strip()

    @property
    def allowed_origins_list(self) -> list[str]:
        """Return ALLOWED_ORIGINS as a parsed list, stripping whitespace."""
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


settings = Settings()
