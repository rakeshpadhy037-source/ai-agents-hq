# AI Agents HQ — Backend Foundation (Phase 1)

## Current status
The FastAPI foundation now includes one-time owner bootstrap, Argon2 password hashing, database-backed opaque sessions, logout/revocation, and an owner identity endpoint. This is a development foundation, not a production deployment.

## Local setup
1. Use Python 3.11 or newer.
2. From this directory, create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env`.
5. Set a long, random `BOOTSTRAP_SECRET` in the local environment file. Never commit it.
6. Start the API: `uvicorn app.main:app --reload`.
7. Apply the versioned schema: `alembic upgrade head` (safe for a fresh local database; existing tables are preserved by the baseline migration).
8. Use the one-time bootstrap endpoint described below, then log in normally.
9. Run tests with `pytest`.

## Owner setup
Send `POST /api/v1/auth/bootstrap` once with JSON `{"email":"owner@example.com","password":"at-least-12-characters"}` and header `X-Bootstrap-Secret: <your local secret>`. The first owner is fixed to internal ID 1. Subsequent bootstrap attempts are rejected. Bootstrap also creates a session.

Login: `POST /api/v1/auth/login` with email and password. The API sets an HttpOnly session cookie and a separate CSRF cookie. Identity: `GET /api/v1/auth/me`. Logout: `POST /api/v1/auth/logout` with header `X-CSRF-Token` equal to the CSRF cookie value; the session is revoked server-side.

## Security notes and remaining gates
- Passwords use Argon2 via `pwdlib`; plaintext passwords are never persisted.
- Only SHA-256 digests of random session tokens are stored. Sessions expire and can be revoked.
- Session cookies are HttpOnly, SameSite=Lax, and Secure automatically in production. All owner-authenticated state-changing requests require the CSRF cookie value echoed in the X-CSRF-Token header.
- Bootstrap requires a secret supplied outside Git and can succeed only once.
- SQLite is for local development. Alembic version `0001_initial_schema` defines the baseline schema. Run `alembic upgrade head` for deployments; production startup deliberately does not call `create_all()`. Review and add a new Alembic revision for every future model/schema change. Configure managed PostgreSQL before production.
- Owner login has a database-backed lockout after five failed attempts per hashed email/client-IP key for 15 minutes; add edge-level rate limiting, email-based recovery/verification, security headers, origin/CSRF policy review, and independent security review before public exposure.
- Permission checks are default-deny and require exact actor/action/resource grants. Sensitive actions additionally require a short-lived, single-use owner approval.
- Owner-only endpoints manage grants and approvals. The internal `app.agent_gateway.execute_local_action(...)` function checks authorization before calling a local-only handler.
- Authorization, single-use approval consumption, and local handler effects share the caller-owned database transaction; failed local handlers roll back approval consumption.
- External side effects and integrations are blocked by the gateway. A trusted agent runtime, authenticated agent identity, tool registry, and independently tested external-action workflow are still required before real agents can execute tools.
- Never commit `.env`, passwords, tokens, or production database credentials.


## Registry and knowledge foundation (Phase 2 groundwork)
- The canonical catalogue defines exactly 108 role records: 1 Commander, 1 Chief of Staff, 1 Knowledge & Memory Manager, 15 department managers, and 90 specialists across 15 departments.
- `POST /api/v1/registry/bootstrap` materializes the catalogue idempotently for the authenticated owner. It creates planned role records only; it does not start agents.
- `GET /api/v1/registry` lists roles. `PATCH /api/v1/registry/{agent_id}/status` lets the owner update lifecycle metadata, but refuses activation until trusted runtime identity and execution integration are complete.
- `POST /api/v1/knowledge`, `GET /api/v1/knowledge`, and `DELETE /api/v1/knowledge/{record_id}` provide an owner-only, source-attributed knowledge store with sensitivity labels and soft archival.
- Knowledge storage is a foundation, not yet semantic search, embeddings, automatic memory extraction, or multi-agent retrieval.


## Trusted agent identity
The owner-only registry API can provision a one-time-display credential for a registered role:
- `POST /api/v1/registry/{agent_id}/credentials` with `{"ttl_days":30}`
- `DELETE /api/v1/registry/{agent_id}/credentials` revokes all credentials for that role.

Only credential hashes are stored. The internal `authenticate_agent_credential` helper resolves a trusted principal from the server-side registry. Provisioning marks a role `configured`, not active. Bearer-authenticated runtime identity and an owner-assigned task queue are now available. The runtime is not yet connected to an AI model provider or the local-action gateway; external side effects remain blocked.


## Authenticated agent task queue
- Owner-only POST /api/v1/tasks assigns a bounded text task to a configured role; GET /api/v1/tasks lists task status and results.
- Agent runtime authenticates with Authorization: Bearer <one-time-provisioned-agent-credential>. GET /api/v1/agent-runtime/identity returns server-derived identity; client-supplied agent IDs are ignored.
- POST /api/v1/agent-runtime/tasks/claim atomically claims the next pending task assigned to that agent.
- POST /api/v1/agent-runtime/tasks/{task_id}/complete and /fail allow only the assigned authenticated agent to finalize a claimed task. State transitions use conditional database updates to prevent duplicate finalization.
- Owner-only POST /api/v1/tasks/{task_id}/cancel lets the owner stop pending or claimed work and cascades cancellation to pending/claimed descendants; cancellation is audited and prevents later claim/completion.
- A claimed agent can delegate child tasks only to roles whose registry reports_to points to that agent. Parent tasks cannot be completed while delegated work remains unresolved; owner-cancelled children count as resolved.
- Task creation, claim, completion, and failure are audit logged. Credentials must be provisioned by the owner and the role must not be paused or retired.
- This is a task transport and lifecycle API, not an autonomous reasoning engine. A separately configured model provider, worker process, retry/lease policy, monitoring, and deployment are still required. No paid model API is called by this code.


## Optional text-only worker (provider disabled by default)
- Run one task: `python -m app.worker --once`; run a polling worker: `python -m app.worker`.
- Configure AIHQ_AGENT_CREDENTIAL for one provisioned role and AIHQ_EXPECTED_AGENT_ID to guard against credential mix-ups.
- The worker refuses to start unless AI_PROVIDER_ENABLED=true and AI_API_BASE_URL, AI_API_KEY, and AI_MODEL are all set. Keep it disabled until the owner explicitly approves provider usage and any associated charges.
- The worker sends only text prompts to an OpenAI-compatible chat-completions endpoint. It receives canonical agent name, role, responsibilities and reporting-manager metadata to scope its prompt. It has no tools and cannot perform external actions. Task content is treated as untrusted input.
- Remote AIHQ and provider endpoints must use HTTPS; plaintext HTTP is accepted only for localhost development. URLs containing embedded credentials, query strings or fragments are rejected before a credential is sent.
- This is an opt-in worker process, not an always-on hosted service. The owner must arrange hosting, secrets management, budgets, monitoring, and scaling before use.


## Owner web console
- The responsive owner console lives in frontend/index.html and is served at / by FastAPI from the same origin.
- The console supports owner sign-in/first-time bootstrap, 108-role registry browsing, one-time agent credential provisioning, pause/resume, task assignment/cancellation, knowledge records, and status summaries.
- Serve the app through the FastAPI process for session-cookie and CSRF behavior. The GitHub Pages copy is a static preview and cannot authenticate unless it is hosted alongside a configured API with an explicit secure deployment design.


## Owner monitoring and audit
- GET /api/v1/monitoring/summary returns role and task counts plus the number of audit events in the last 24 hours.
- GET /api/v1/audit-events?limit=100 returns the most recent owner-visible audit events (limit capped at 200).
- Both endpoints require an authenticated owner session; the web console displays the recent audit feed.


## Permission inventory
- GET /api/v1/permissions/grants and GET /api/v1/permissions/approvals list the latest owner-visible grant and approval records (up to 200 each).
- The web console can create/revoke exact permission grants and issue short-lived, one-time approvals for sensitive actions. The existence of a grant or approval does not enable external execution; the gateway still blocks external effects.


## Login throttling
- Failed owner logins are counted using a SHA-256 digest of normalized email plus the direct client IP, not raw email/IP fields in the throttle table.
- Five failures trigger a 15-minute lockout and a Retry-After response. A successful login clears the counter. Deployments behind proxies must configure trusted proxy handling carefully; never trust arbitrary forwarded-IP headers.


## Response security headers
- The API and owner console send nosniff, frame-deny, referrer-policy and restrictive permissions-policy headers. API responses are marked no-store. Production mode adds HSTS; terminate TLS correctly before enabling production mode.

## Database migrations
The current schema is versioned with Alembic revision `0001_initial_schema`. From the `backend/` directory, apply it with `alembic upgrade head`. Production startup intentionally skips automatic table creation; apply migrations as a deployment step before starting the API. CI checks a fresh SQLite upgrade and runs `alembic check` to detect drift between ORM metadata and the migration history. Create a new revision for every future schema change; never edit an already-applied revision.
