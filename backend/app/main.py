"""AI Agents HQ Phase 1 API with one-time owner bootstrap and sessions."""
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timedelta
import hashlib
import hmac
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from typing import Literal
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, engine, get_db
from app.models import AuditEvent, Owner, OwnerSession, OwnerApproval, PermissionGrant, LoginAttempt
from app.permission_engine import SENSITIVE_ACTIONS
from app.security import (
    create_session_token,
    digest_session_token,
    hash_password,
    verify_password,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Local development/tests retain automatic schema creation for convenience.
    # Production schema changes are applied explicitly with: alembic upgrade head.
    if settings.environment != "production":
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="Phase 1 API. Owner authentication is enabled; production hardening remains required.",
    lifespan=lifespan,
)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path.startswith(f"{settings.api_prefix}/"):
        response.headers["Cache-Control"] = "no-store"
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


class BootstrapInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=1024)


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)


def _audit(db: Session, action: str, detail: str) -> None:
    db.add(AuditEvent(action=action, detail=detail[:500], created_at=datetime.utcnow()))


def _set_session_cookies(response: Response, raw_token: str, csrf_token: str) -> None:
    common = {
        "httponly": True,
        "secure": settings.secure_cookies or settings.environment == "production",
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(
        settings.session_cookie_name,
        raw_token,
        max_age=settings.session_ttl_hours * 3600,
        **common,
    )
    response.set_cookie(
        "aihq_csrf",
        csrf_token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=False,
        secure=common["secure"],
        samesite="lax",
        path="/",
    )


def _issue_session(db: Session, response: Response, owner: Owner) -> None:
    raw_token = create_session_token()
    csrf_token = secrets.token_urlsafe(32)
    db.add(
        OwnerSession(
            token_hash=digest_session_token(raw_token),
            csrf_hash=hashlib.sha256(csrf_token.encode()).hexdigest(),
            owner_id=owner.id,
            expires_at=datetime.utcnow() + timedelta(hours=settings.session_ttl_hours),
        )
    )
    _set_session_cookies(response, raw_token, csrf_token)


def _current_session(
    request: Request, db: Session = Depends(get_db)
) -> tuple[Owner, OwnerSession]:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Authentication required")
    token_hash = digest_session_token(raw_token)
    session = db.get(OwnerSession, token_hash)
    now = datetime.utcnow()
    if not session or session.revoked_at is not None or session.expires_at <= now:
        raise HTTPException(status_code=401, detail="Session is invalid or expired")
    if request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        csrf_cookie = request.cookies.get("aihq_csrf")
        csrf_header = request.headers.get("X-CSRF-Token")
        if (
            not csrf_cookie or not csrf_header
            or not hmac.compare_digest(csrf_cookie, csrf_header)
            or not hmac.compare_digest(
                hashlib.sha256(csrf_header.encode("utf-8")).hexdigest(),
                session.csrf_hash,
            )
        ):
            raise HTTPException(status_code=403, detail="CSRF validation failed")
    owner = db.get(Owner, session.owner_id)
    if not owner:
        raise HTTPException(status_code=401, detail="Owner account unavailable")
    return owner, session


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "ai-agents-hq-api"}


@app.get(f"{settings.api_prefix}/status", tags=["system"])
def api_status() -> dict[str, str]:
    return {"status": "foundation", "authentication": "owner_session_enabled"}


@app.post(f"{settings.api_prefix}/auth/bootstrap", status_code=201, tags=["owner-auth"])
def bootstrap_owner(
    payload: BootstrapInput,
    response: Response,
    x_bootstrap_secret: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    configured = settings.bootstrap_secret
    if not configured or not x_bootstrap_secret or not hmac.compare_digest(
        configured, x_bootstrap_secret
    ):
        raise HTTPException(status_code=403, detail="Owner bootstrap is not authorized")
    if db.get(Owner, 1) is not None:
        raise HTTPException(status_code=409, detail="Owner account is already initialized")
    owner = Owner(id=1, email=str(payload.email).lower(), password_hash=hash_password(payload.password))
    db.add(owner)
    _audit(db, "owner_bootstrap", "Initial owner account created")
    try:
        db.flush()
        _issue_session(db, response, owner)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Owner account is already initialized")
    return {"status": "owner_initialized"}


@app.post(f"{settings.api_prefix}/auth/login", tags=["owner-auth"])
def login(
    payload: LoginInput,
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    email = str(payload.email).lower()
    client_ip = request.client.host if request.client else "unknown"
    attempt_key = hashlib.sha256(f"{email}|{client_ip}".encode("utf-8")).hexdigest()
    now = datetime.utcnow()
    attempt = db.get(LoginAttempt, attempt_key)
    if attempt and attempt.blocked_until and attempt.blocked_until > now:
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Try again after the temporary lockout.",
            headers={"Retry-After": str(max(1, int((attempt.blocked_until - now).total_seconds())))},
        )
    if attempt and now - attempt.window_started_at > timedelta(minutes=15):
        attempt.attempts = 0
        attempt.window_started_at = now
        attempt.blocked_until = None

    owner = db.scalar(select(Owner).where(Owner.email == email))
    if not owner or not verify_password(payload.password, owner.password_hash):
        if attempt is None:
            attempt = LoginAttempt(key_hash=attempt_key, attempts=0, window_started_at=now)
            db.add(attempt)
        attempt.attempts += 1
        attempt.updated_at = now
        if attempt.attempts >= 5:
            attempt.blocked_until = now + timedelta(minutes=15)
        _audit(db, "login_failed", "Invalid owner login attempt")
        db.commit()
        if attempt.blocked_until and attempt.blocked_until > now:
            raise HTTPException(
                status_code=429,
                detail="Too many failed login attempts. Try again after the temporary lockout.",
                headers={"Retry-After": "900"},
            )
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if attempt is not None:
        db.delete(attempt)
    _issue_session(db, response, owner)
    _audit(db, "login_succeeded", "Owner authenticated")
    db.commit()
    return {"status": "authenticated"}


@app.get(f"{settings.api_prefix}/auth/me", tags=["owner-auth"])
def owner_me(current: tuple[Owner, OwnerSession] = Depends(_current_session)) -> dict[str, str]:
    owner, _ = current
    return {"email": owner.email, "role": "owner"}


@app.post(f"{settings.api_prefix}/auth/logout", tags=["owner-auth"])
def logout(
    response: Response,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    x_csrf_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    owner, session = current
    # Header value is compared with the CSRF value held by the session record.
    if not x_csrf_token or not hmac.compare_digest(
        hashlib.sha256(x_csrf_token.encode()).hexdigest(), session.csrf_hash
    ):
        raise HTTPException(status_code=403, detail="CSRF validation failed")
    session.revoked_at = datetime.utcnow()
    _audit(db, "logout", f"Owner {owner.id} logged out")
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie("aihq_csrf", path="/")
    return {"status": "logged_out"}



class PermissionGrantInput(BaseModel):
    actor_type: Literal["agent", "department_manager"]
    actor_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    action: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    resource: str = Field(min_length=1, max_length=255)


class OwnerApprovalInput(BaseModel):
    actor_type: Literal["agent", "department_manager"]
    actor_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    action: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    resource: str = Field(min_length=1, max_length=255)
    expires_in_minutes: int = Field(default=10, ge=1, le=30)


@app.post(f"{settings.api_prefix}/permissions/grants", status_code=201, tags=["owner-permissions"])
def create_permission_grant(
    payload: PermissionGrantInput,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    owner, _ = current
    existing = db.scalar(select(PermissionGrant).where(
        PermissionGrant.actor_type == payload.actor_type,
        PermissionGrant.actor_id == payload.actor_id,
        PermissionGrant.action == payload.action,
        PermissionGrant.resource == payload.resource,
        PermissionGrant.revoked_at.is_(None),
    ))
    if existing:
        raise HTTPException(status_code=409, detail="This exact permission grant already exists")
    grant = PermissionGrant(
        actor_type=payload.actor_type,
        actor_id=payload.actor_id,
        action=payload.action,
        resource=payload.resource,
        granted_by_owner_id=owner.id,
    )
    db.add(grant)
    _audit(db, "permission_granted",
           f"Owner {owner.id} granted {payload.actor_type}:{payload.actor_id} {payload.action} {payload.resource}")
    db.commit()
    db.refresh(grant)
    return {"grant_id": grant.id, "status": "granted"}


@app.delete(f"{settings.api_prefix}/permissions/grants/{{grant_id}}", tags=["owner-permissions"])
def revoke_permission_grant(
    grant_id: int,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    owner, _ = current
    grant = db.get(PermissionGrant, grant_id)
    if not grant or grant.revoked_at is not None:
        raise HTTPException(status_code=404, detail="Active permission grant not found")
    grant.revoked_at = datetime.utcnow()
    _audit(db, "permission_revoked", f"Owner {owner.id} revoked grant {grant_id}")
    db.commit()
    return {"status": "revoked"}


@app.post(f"{settings.api_prefix}/permissions/approvals", status_code=201, tags=["owner-permissions"])
def create_owner_approval(
    payload: OwnerApprovalInput,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    owner, _ = current
    if payload.action not in SENSITIVE_ACTIONS:
        raise HTTPException(status_code=422, detail="Owner approval records are reserved for sensitive actions")
    approval_id = secrets.token_urlsafe(24)
    approval = OwnerApproval(
        id=approval_id,
        actor_type=payload.actor_type,
        actor_id=payload.actor_id,
        action=payload.action,
        resource=payload.resource,
        approved_by_owner_id=owner.id,
        expires_at=datetime.utcnow() + timedelta(minutes=payload.expires_in_minutes),
    )
    db.add(approval)
    _audit(db, "owner_approval_issued",
           f"Owner {owner.id} approved {payload.actor_type}:{payload.actor_id} {payload.action} {payload.resource} for {payload.expires_in_minutes} minutes")
    db.commit()
    return {"approval_id": approval_id, "status": "approved",
            "expires_in_minutes": str(payload.expires_in_minutes)}


@app.get(f"{settings.api_prefix}/permissions/grants", tags=["owner-permissions"])
def list_permission_grants(
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    rows = db.scalars(select(PermissionGrant).order_by(PermissionGrant.created_at.desc()).limit(200)).all()
    return {"total": len(rows), "grants": [
        {"grant_id": row.id, "actor_type": row.actor_type, "actor_id": row.actor_id,
         "action": row.action, "resource": row.resource,
         "created_at": row.created_at.isoformat(),
         "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None}
        for row in rows
    ]}


@app.get(f"{settings.api_prefix}/permissions/approvals", tags=["owner-permissions"])
def list_owner_approvals(
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    now = datetime.utcnow()
    rows = db.scalars(select(OwnerApproval).order_by(OwnerApproval.created_at.desc()).limit(200)).all()
    return {"total": len(rows), "approvals": [
        {"approval_id": row.id, "actor_type": row.actor_type, "actor_id": row.actor_id,
         "action": row.action, "resource": row.resource,
         "created_at": row.created_at.isoformat(), "expires_at": row.expires_at.isoformat(),
         "consumed_at": row.consumed_at.isoformat() if row.consumed_at else None,
         "status": "consumed" if row.consumed_at else ("expired" if row.expires_at <= now else "available")}
        for row in rows
    ]}


# Registry routes are imported after auth dependencies are defined to avoid
# accepting caller-supplied owner or agent identities.
from app.registry import router as registry_router
app.include_router(registry_router)

from app.agent_runtime import router as agent_runtime_router
app.include_router(agent_runtime_router)

# Serve the owner console from the same origin so session cookies and CSRF work without CORS.
frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
if frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
