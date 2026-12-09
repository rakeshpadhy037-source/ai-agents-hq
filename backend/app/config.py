"""Centralized environment-backed application settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Agents HQ API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./ai_agents_hq.db"
    bootstrap_secret: str | None = None
    session_cookie_name: str = "aihq_session"
    session_ttl_hours: int = 12
    secure_cookies: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
