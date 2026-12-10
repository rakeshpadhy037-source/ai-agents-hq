# AI AGENTS HQ — SECURITY AND PERMISSIONS

## Purpose
Protect the platform, its data, users, and AI agents through server-enforced, least-privilege access.

## Security Principles
- Deny access unless an exact permission grant exists.
- Never treat an agent's own request or claim as owner approval.
- Sensitive actions require a separate, explicit, time-limited owner approval.
- Bind approvals to one actor, one action, and one exact resource.
- Consume approvals once; reject expired, mismatched, revoked, or replayed approvals.
- Record authorization decisions and permission changes in the audit log.
- Keep secrets out of source control and use secure transport in deployment.

## User and Agent Roles
- Platform Owner
- Administrator (future; no implicit owner privileges)
- Department Manager
- Specialist Agent
- Read-Only User

## Implemented Permission Model (Phase 1 foundation)
1. Permission grants are exact matches on actor type, actor ID, action, and resource.
2. A missing grant, mismatched actor, different resource, or revoked grant is denied.
3. Sensitive actions are: `external_send`, `publish`, `purchase`, `payment`, `delete`, `deploy`, `permission_change`, `account_change`, and `secret_access`.
4. A sensitive action requires both an active exact permission grant and a valid owner approval.
5. Owner approvals expire after a configured short period (1–30 minutes) and can be consumed only once.
6. The authorization service records allowed and denied decisions.
7. Owner-only API endpoints create/revoke grants and issue approvals. They require an authenticated owner session.

## API Endpoints
- `POST /api/v1/permissions/grants` — owner creates an exact permission grant.
- `DELETE /api/v1/permissions/grants/{grant_id}` — owner revokes a grant.
- `POST /api/v1/permissions/approvals` — owner issues a short-lived approval for a sensitive action.
- The internal `app.agent_gateway.execute_local_action(...)` path calls the permission engine before invoking a local-only handler. Actor identity must be supplied by a trusted internal runtime, never accepted from an untrusted client.

## Critical Integration Boundary
The permission engine and internal local-only execution gateway are implemented and covered by tests. The gateway is not yet connected to a real agent runtime or public execution endpoint. External side-effect handlers are explicitly blocked in this foundation build, including publishing, messaging, payments, deployment, and external integrations. Do not enable autonomous agent execution until runtime identity, tool registration, and the external-action approval lifecycle are integrated and independently tested. UI hiding is not a security boundary; every action must be checked server-side at execution time.

## Data Protection and Incident Handling
- Protect user information and restrict private data to explicitly granted resources.
- Use managed PostgreSQL, versioned migrations, encrypted transport, backup and recovery before production.
- Detect suspicious activity, restrict affected access, record the incident, notify the owner, and review the cause.

## Remaining Production Gates
Edge-level/distributed rate limiting, email recovery/verification, security headers, origin/CSRF policy review, versioned migrations, production database configuration, runtime hosting/integration, and independent security review remain outstanding. This code is not production-ready.


## Registry and knowledge controls
- The 108-role catalogue is code-owned and count-validated. Owners can materialize it, inspect it, and change non-active lifecycle states.
- The API rejects an `active` status transition until trusted runtime identity and execution integration are complete. A registry record is a role definition, not a running agent.
- Registry and knowledge endpoints require an authenticated owner session. Knowledge records retain source labels, sensitivity labels, creator attribution, and soft-archive timestamps.
- Semantic retrieval, tenant-level data isolation, encryption-at-rest policy, retention automation, and agent-scoped knowledge grants remain future hardening work.


## Trusted agent credentials
- Agent credentials are generated only through owner-authenticated registry routes.
- Raw credentials are shown once; only SHA-256 digests are persisted.
- Credentials are time-limited (1–90 days), revocable, and resolved to agent identity from the server-side registry.
- Paused, retired, and unprovisioned roles cannot authenticate.
- Credential provisioning changes a role to `configured`, never `active`.
- The gateway remains local-only and is not yet wired to the task runtime. Bearer-authenticated agent identity and owner-assigned task lifecycle endpoints are implemented; they do not grant tool execution or external side effects.


## Authenticated agent task runtime boundary
- Runtime requests authenticate with an owner-provisioned bearer credential; the server resolves agent identity from the credential hash and registry row. Caller-supplied identity headers or payload claims are not trusted.
- Only configured/testing/active roles with valid, unexpired, non-revoked credentials can authenticate; paused, retired, and planned roles are rejected.
- Owners assign tasks to configured roles. Agents can claim only tasks assigned to their own server-derived identity and can finalize only tasks they have claimed.
- Claim and finalization transitions use conditional database updates to reduce race/replay risks. Owners can cancel pending or claimed tasks; cancellation cascades through pending/claimed descendants. Cancellation and all task lifecycle transitions are audited.
- Agent delegation is restricted to direct reports in the canonical registry hierarchy. Parent tasks cannot be completed until delegated child tasks are completed or owner-cancelled.
- The task API transports text input and results only. It does not execute model-generated code, call external tools, publish, message, pay, deploy, or delete.
- Tasks are claimed with a five-minute lease, renewable only by the authenticated assigned agent through its heartbeat endpoint. Expired leases are recovered when that agent next polls; tasks are retried up to three claims, then marked failed and audited. This bounds automatic recovery but does not provide exactly-once execution: external side effects remain disabled, and any future side-effect integration must use idempotency controls.


## Optional model worker boundary
- The worker is disabled by default and requires an explicit environment opt-in plus a provider URL, key, and model. Provider calls may incur charges; do not enable without owner approval and budget controls.
- The worker is text-only: no browser, shell, code execution, messaging, publishing, payments, or external tool adapters are available. It submits text results only.
- Treat all task input as untrusted. The worker's system instruction explicitly rejects attempts to override its constraints or request external actions.
- Provider key rotation, spend limits, provider data-retention review, worker hosting, and operational controls remain owner responsibilities before deployment.


## Monitoring and audit visibility
- Owner-authenticated monitoring endpoints expose aggregate agent/task status counts and recent audit events. The API caps audit listing to 200 records per request.
- Audit details are intended for operational review and must never include raw credentials, passwords, session tokens, or provider keys. Retention, export controls, alerting and tamper-resistant log storage remain production hardening tasks.


## Owner permission inventory
- Owner-only read endpoints expose recent permission grants and approval state, including revoked, consumed and expired records.
- The owner console can create/revoke exact grants and issue short-lived approvals. Approval records alone do not authorize a public endpoint or bypass the execution gateway's external-effect block.


## Owner login throttling
- A database-backed lockout tracks failures by a SHA-256 digest of normalized email plus direct client IP, avoiding raw identifiers in the throttle table.
- Five consecutive failures trigger a 15-minute lockout with Retry-After; successful authentication clears the counter.
- This is application-level throttling, not a substitute for edge/WAF rate limits, bot protection, or careful trusted-proxy configuration in production.


## HTTP response hardening
- Baseline headers include X-Content-Type-Options, X-Frame-Options, Referrer-Policy and Permissions-Policy. API responses use Cache-Control: no-store.
- HSTS is enabled when ENVIRONMENT=production. TLS termination, proxy configuration, CSP design, dependency scanning and external security review remain deployment requirements.
