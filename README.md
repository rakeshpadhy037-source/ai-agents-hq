# AI Agents HQ

Independent, owner-governed AI workforce platform built around the canonical 108-role structure.

## Official workforce structure
- 1 AI Commander
- 1 Chief of Staff
- 1 Knowledge & Memory Manager
- 15 Department Managers
- 90 Specialist Agents

## Current working foundation
- FastAPI backend with owner bootstrap, sign-in, secure sessions, CSRF protection and login throttling.
- Owner console for registry, agent credentials, tasks, knowledge, permissions, approvals and audit review.
- Canonical 108-role registry with owner-controlled credential provisioning and rotation.
- Agent task queue with authenticated identity, task claim/completion, direct-report delegation and owner cancellation.
- Optional text-only model worker; provider calls disabled by default.
- Default-deny permission engine, one-time owner approvals and local-only execution gateway.
- GitHub Actions backend test suite: latest verified run passed 44 tests.

## Android app
A native Kotlin + Jetpack Compose client now lives in `android/`. It includes owner sign-in using the backend's cookie/CSRF session contract, a command dashboard, the 108-role registry view, task creation/cancellation, task list and sign-out. See [Android build and setup](android/README.md). The Android CI workflow builds and uploads a debug APK artifact when successful; the first build is still awaiting verification, so this is not yet a release APK.

## Quick start (local development)
1. Use Python 3.12 or newer.
2. Open `backend/`, create a virtual environment and install `requirements.txt`.
3. Copy `backend/.env.example` to `backend/.env`.
4. Set a long random `BOOTSTRAP_SECRET` locally. Never commit it.
5. Start the API from `backend/`: `uvicorn app.main:app --reload`.
6. Open `http://127.0.0.1:8000` for the owner console.
7. Complete one-time owner setup with the local bootstrap secret.

Run backend tests from `backend/` with `pytest -q`.

See [backend setup and API details](backend/README.md), [the seven-phase plan](PROJECT_PLAN.md), [the canonical registry](AGENT_REGISTRY.md), and [security boundaries](SECURITY_AND_PERMISSIONS.md).

## Important safety and readiness notes
- A role in the catalogue is a role definition, not a running autonomous agent.
- Agent credentials are shown once and stored only as hashes. Provision and rotate them carefully.
- The model worker is disabled by default. Enabling a paid provider may incur charges and requires owner approval.
- External actions—including publishing, messaging, purchases, payments, deletion, deployment and permission changes—are not enabled through the agent gateway.
- Production still requires versioned migrations, managed database/secrets, recovery and verification flows, edge-level rate limiting, worker hosting, backups, monitoring and independent security review.
- No production deployment, public launch or merge to `main` has been performed.

## Development branch
Current development is on `phase-1-foundation`. The `main` branch remains unchanged.
