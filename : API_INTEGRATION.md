# AI AGENTS HQ — API INTEGRATION

## Purpose
Connect owner workflows, agent task transport and optional AI providers through secure APIs.

## Implemented API Components
- FastAPI owner authentication and CSRF-protected owner mutations.
- Database-backed owner sessions and login throttling.
- Exact permission grants and owner approvals.
- Agent registry, hashed/revocable agent credentials and server-derived runtime identity.
- Owner task assignment, agent claim/complete/fail, direct-report delegation and cascading owner cancellation.
- Owner-only monitoring, audit, permission and approval inventory endpoints.
- Local-only execution gateway; external side effects are blocked.

## Optional AI Provider Worker
- `backend/app/worker.py` is an opt-in, text-only worker using an OpenAI-compatible chat-completions endpoint.
- Provider calls are disabled by default. Enabling them requires explicit environment configuration and may incur charges.
- The worker has no browser, shell, arbitrary code execution, messaging, publishing, payment or deployment tools.
- A provider is not configured in this repository and no paid API has been called.

## API Security
- Keep API keys in server-side environment variables or a managed secrets service.
- Never expose provider keys or agent credentials in frontend code.
- Validate requests and enforce server-derived agent identity.
- Require owner CSRF tokens for cookie-authenticated state changes.
- Use exact permission grants and owner approvals for sensitive operations.
- Log errors without recording raw credentials or tokens.

## Remaining Work
- Provider-specific adapters, budgets, usage metering and provider data-retention review.
- Worker hosting, health checks, retry/lease policy and scaling.
- Workflow scheduling, event delivery and automated Commander orchestration.
- Edge-level rate limiting, migrations, recovery and production deployment controls.
