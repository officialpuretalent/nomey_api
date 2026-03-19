from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # AI — model is never hardcoded; always read from environment
    gemini_api_key: str
    gemini_model: str = "gemini-3.1-pro-preview"
    ai_timeout_seconds: int = 30
    ai_max_retries: int = 3

    # Confidence thresholds — below these, the pipeline asks for clarification
    extraction_min_confidence: float = 0.75
    classification_min_confidence: float = 0.70

    # Database (Supabase PostgreSQL)
    # Accepts both postgresql:// and postgresql+asyncpg:// — normalised below
    database_url: str = ""

    # Firebase — used to verify ID tokens from the Flutter client
    firebase_project_id: str = ""

    # Service
    debug: bool = False
    default_jurisdiction: str = "ZA"
    port: int = 8000

    @property
    def async_database_url(self) -> str:
        """Always returns a postgresql+asyncpg:// URL for SQLAlchemy async engine."""
        url = self.database_url
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
