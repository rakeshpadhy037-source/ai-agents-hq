"""Minimal API entry point for the Phase 1 backend foundation."""
from fastapi import FastAPI

from app.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Private foundation API for AI Agents HQ. Authentication is not enabled yet.",
)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "ai-agents-hq-api"}


@app.get(f"{settings.api_prefix}/status", tags=["system"])
def api_status() -> dict[str, str]:
    return {"status": "foundation", "authentication": "not_configured"}
