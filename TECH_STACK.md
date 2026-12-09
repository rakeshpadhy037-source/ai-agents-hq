# AI AGENTS HQ — TECHNOLOGY STACK

## Implemented Development Stack
- Backend: Python 3.12, FastAPI.
- Data access: SQLAlchemy 2.x.
- Local database: SQLite by default; database URL is configurable for PostgreSQL.
- Frontend: responsive HTML, CSS and vanilla JavaScript, served by FastAPI from the same origin.
- Agent worker: Python async worker using HTTPX and an OpenAI-compatible chat-completions interface; disabled by default.
- Tests: Pytest and FastAPI TestClient.
- CI: GitHub Actions backend test workflow.

## Architecture
- Owner authentication and session security.
- Canonical 108-role registry.
- Agent credentials and server-derived principals.
- Owner-assigned task queue with hierarchical direct-report delegation.
- Governed knowledge records.
- Default-deny permission engine and owner approval records.
- Local-only action gateway.
- Audit and monitoring APIs.

## Configurable / Not Yet Finalized
- Production PostgreSQL hosting and connection pooling.
- Versioned schema migrations.
- AI provider and model selection.
- Worker hosting and orchestration infrastructure.
- Event bus, queue broker and workflow scheduler.
- Secrets manager, backups and observability stack.

## Security and Cost
- No model provider is configured by default.
- AI_PROVIDER_ENABLED defaults to false.
- Never enable a paid provider without owner approval, budget controls and data-handling review.
- No production deployment or public launch has been performed.
