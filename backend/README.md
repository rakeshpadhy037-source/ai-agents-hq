# AI Agents HQ — Backend Foundation (Phase 1)

## Status
This is an initial FastAPI foundation, not a deployed service. It currently exposes a health endpoint and security primitives. Owner login, account bootstrap, persistent sessions, database migrations, email verification, rate limiting, and permission enforcement are **not implemented yet**.

## Local setup

1. Use Python 3.11 or newer.
2. From this `backend` directory, create a virtual environment: `python -m venv .venv`.
3. Activate it, then install dependencies: `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` if you need to override local settings.
5. Start the API: `uvicorn app.main:app --reload`.
6. Check `http://127.0.0.1:8000/health` and API docs at `http://127.0.0.1:8000/docs`.
7. Run tests with `pytest` from this directory.

## Security decisions
- Password hashing uses Argon2 through `pwdlib`; plaintext passwords must never be stored or logged.
- Session tokens are generated as high-entropy opaque values. Persist only `digest_session_token(token)`, never the raw token.
- No secrets, API keys, owner passwords, or production connection strings belong in Git.
- The SQLite URL is for local development only. Production database choice and hosting must be reviewed before deployment.
- Sensitive external actions remain blocked until an explicit owner approval is recorded and validated server-side.

## Next implementation gates
1. Select and configure the production database; add migrations.
2. Implement one-time owner bootstrap with a secret supplied outside Git and disabled after first use.
3. Add persistent, expiring, revocable sessions with secure cookie settings and CSRF protection.
4. Add login throttling, audit events, account recovery, and automated security tests.
5. Implement role/permission checks and an approval ledger before enabling agent tools.

Do not treat the health endpoint or helper functions as a complete authentication system.
