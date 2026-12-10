# AI Agents HQ

## Project Vision
Build an independent, modular AI Agents platform with 108 specialized AI agent roles.

## Organizational Structure
- 1 AI Commander
- 15 Department Managers
- 90 Specialist Agents
- 1 Chief of Staff
- 1 Knowledge & Memory Manager

Total: 108 AI Agent roles.

## Core Modules
1. AI Command Center
2. Agent Management
3. Department Management
4. Task Assignment and Delegation
5. Agent Communication
6. Shared Knowledge Base
7. Memory Management
8. Workflow Automation
9. Performance Monitoring and Audit
10. Admin Dashboard
11. Security and Permissions
12. Reports and Analytics

## Development Principles
- Mobile-friendly development and Android-browser compatibility.
- Prefer free and open-source tools; no paid provider calls without owner approval.
- Modular, testable and scalable architecture.
- Human approval for sensitive actions.
- Secure API key and credential management.
- Test every feature before release.
- Preserve the canonical 108-role structure.

## Seven-Phase Roadmap
1. Project foundation and AI Commander.
2. Chief of Staff and Knowledge Manager.
3. 15 Department Managers.
4. 90 Specialist Agents.
5. Agent collaboration and automation.
6. Testing, security and monitoring.
7. Deployment and launch.

## Verified implementation status

### Phase 1 — Foundation (substantial foundation implemented; production gates remain)
- Native Android client foundation added in `android/` with Kotlin, Jetpack Compose, first-run owner bootstrap using the one-time server secret with password confirmation, scroll/keyboard-aware sign-in layout, unauthenticated backend health check from the sign-in screen, owner sign-in, cookie/CSRF handling, dashboard summary, registry, task views, and a read-only Security tab for permission grants, owner approvals and audit events. Latest verified Android CI run #30 passed and uploaded the `ai-agents-hq-debug-apk` artifact (run `48473017283`, commit `5b877d354064fde08cd1bc113883a506c4867def`). The subsequent first-run owner-bootstrap UI (including password confirmation) and request-header changes are committed on `phase-1-foundation` but still need a fresh Android CI build; the GitHub connector has not reported a workflow run for these newer commits. The APK is a debug artifact only; it has not been installed or device-validated, and there is no production release signing.
- FastAPI backend, owner bootstrap/login, Argon2 password hashing, opaque database sessions, logout/revocation, CSRF checks on owner mutations, database-backed login lockout, baseline security response headers.
- Exact permission grants, time-limited single-use owner approvals, audit logging and a local-only execution gateway. External side effects remain blocked.
- Responsive owner console served from FastAPI on the same origin.
- Owner controls for registry, one-time agent credentials, task assignment/cancellation, knowledge, permissions, approvals and audit review.

### Phase 2 — Chief of Staff and Knowledge Manager (role/data groundwork implemented)
- Canonical catalogue contains exactly 108 roles, including the Chief of Staff and Knowledge & Memory Manager.
- Owner-controlled registry bootstrap and governed knowledge records exist.
- Chief of Staff (`COS-001`) can inspect its own actively leased coordination task and direct child task results through an agent-authenticated, read-only coordination endpoint; access is restricted to the Chief of Staff principal and audited.
- Knowledge & Memory Manager (`KMM-001`) has an agent-authenticated, read-only knowledge retrieval endpoint with bounded lexical search across title/content/category/source, optional category filtering, and a 1–100 result limit. Only active public/internal records are visible; confidential and archived records remain excluded, and reads are audited. This is lexical search, not semantic/vector retrieval.
- The owner knowledge API also supports bounded lexical search with category filtering and a 1–100 result limit. Owner access can retrieve confidential active records; archived records remain excluded. The native Android app now includes a Knowledge tab for owner search and record review.
- The native Android app supports owner-controlled knowledge record creation with sensitivity selection. Its searchable Agent Directory shows canonical responsibilities and supports one-time credential provisioning/rotation, pause/resume and confirmed credential revocation; raw credentials can be copied from the one-time dialog and are cleared from app memory on sign-out. Android debug build #30 completed successfully after the expanded task-detail UI; the APK remains a debug artifact and has not been installed or device-tested.
- These are governed API capabilities, not autonomous executive reasoning or semantic memory. Automated planning, semantic retrieval, embeddings and automated memory extraction are not implemented yet.
- Authenticated agent identity now includes canonical name, role, responsibilities and reporting manager. The opt-in text-only worker injects this metadata into its system prompt so provisioned manager/specialist roles receive role-specific task boundaries; provider use remains disabled by default.

### Phases 3–4 — Department Managers and Specialists (catalogue only)
- All 15 department manager and 90 specialist role definitions exist in the canonical catalogue.
- Canonical name, role, responsibilities and reporting-manager metadata now flow into authenticated worker identity and the opt-in text-only worker prompt. Dedicated evaluated prompts, credentials, model workers and performance monitoring are still not complete for all 105 manager/specialist roles.

### Phase 5 — Collaboration (task transport and hierarchy groundwork implemented)
- Authenticated agents can claim assigned tasks, submit results and delegate to direct reports in the canonical hierarchy.
- Parent completion waits for unresolved child work. Owner cancellation cascades through pending/claimed descendants.
- Task claims now use five-minute renewable leases, authenticated heartbeats and a three-attempt ceiling. Expired leases are recovered to the queue or marked failed at the retry limit, with audit events.
- A text-only opt-in worker exists. It is disabled by default and has no external tools; transient worker failures use bounded exponential backoff.
- Owner-authenticated `/commander/plan` creates a deterministic, non-executing plan draft and queues a parent task for a configured Commander. `GET /commander/plans/{task_id}` lets the owner track its status, retry count, draft and eventual worker result. `GET /commander/plans/{task_id}/workflow` returns the owner-scoped nested delegation tree and a deterministic roll-up of recorded completed outputs, failed tasks and open tasks; it does not invent an AI synthesis. These endpoints use canonical department routing, state that autonomous reasoning is off, and do not perform side effects. The Commander still needs a trusted worker/provider and follow-on implementation to refine plans autonomously.
- Chief of Staff coordination inspection now exposes direct child task status/results only while COS holds an active lease; existing delegation continues to enforce canonical direct-report relationships.
- A full workflow scheduler, event bus, durable distributed worker coordination, autonomous Commander reasoning and always-on workers remain outstanding.

### Phase 6 — Testing and Security (ongoing)
- Backend CI run #133 passed: 64 tests and fresh-database Alembic migration/model-parity checks, including a regression test proving SQL wildcard characters are treated literally during Knowledge Manager search. Worker validation now accepts only HTTPS remotely or HTTP on localhost, and rejects embedded credentials, query strings, fragments and unsupported schemes. Regression tests cover nested Commander → Chief of Staff → Department Manager delegation, consolidated outputs, failed-child escalation, Chief of Staff lease-scoped coordination, and bounded Knowledge Manager retrieval/search. CI #110 exposed a newline-prefix mismatch, fixed before #111.
- Alembic baseline revision `0001_initial_schema` now versions all current tables and indexes. Production startup no longer calls `create_all()`; deployments must explicitly run `alembic upgrade head`.
- Security controls are tested, but independent security review, edge-level rate limiting, recovery/verification, secrets management, backup/restore drills and production monitoring remain required.

### Phase 7 — Deployment and Launch (not started)
- No production deployment, paid provider activation, public launch or merge to main has been performed.
- Development continues on `phase-1-foundation`; main remains unchanged.

## Important Rules
- Do not remove features without approval.
- Document decisions and verify service limits before choosing infrastructure.
- Never commit passwords, tokens, API keys or production secrets.
- Never enable paid services, publish externally, deploy or merge to main without owner approval.
