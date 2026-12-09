"""Centralized environment-backed application settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Agents HQ API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    # Local development only. Production must provide a managed PostgreSQL URL.
    database_url: str = "sqlite:///./ai_agents_hq.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
