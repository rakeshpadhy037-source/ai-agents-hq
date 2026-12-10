"""Hashed, revocable credentials for trusted internal agent runtimes.

Raw credentials are returned only at provisioning time. Callers must never
accept actor IDs from an untrusted client as proof of agent identity.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AgentCredential, AgentRegistry


@dataclass(frozen=True)
class AgentPrincipal:
    agent_id: str
    agent_type: str
    department: str
    name: str
    role: str
    responsibilities: str
    reports_to: str


def _digest(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_agent_credential(
    db: Session, *, agent_id: str, owner_id: int, ttl_days: int = 30
) -> str:
    """Create a one-time-display credential for an existing non-retired role."""
    if not 1 <= ttl_days <= 90:
        raise ValueError("Credential lifetime must be between 1 and 90 days")
    role = db.get(AgentRegistry, agent_id)
    if role is None:
        raise ValueError("Agent role is not registered")
    if role.status in {"paused", "retired", "active"}:
        raise ValueError("Role must be planned, configured, or testing to provision")
    # Provisioning is credential rotation: invalidate every prior key first.
    revoke_agent_credentials(db, agent_id=agent_id)
    raw = "aihq_agent_" + secrets.token_urlsafe(48)
    db.add(AgentCredential(
        agent_id=agent_id,
        token_hash=_digest(raw),
        created_by_owner_id=owner_id,
        expires_at=datetime.utcnow() + timedelta(days=ttl_days),
    ))
    role.status = "configured"
    role.version += 1
    db.flush()
    return raw


def authenticate_agent_credential(db: Session, raw_token: str) -> AgentPrincipal | None:
    """Resolve a credential to a server-derived principal; never trust client IDs."""
    if not raw_token or len(raw_token) > 256:
        return None
    credential = db.scalar(select(AgentCredential).where(
        AgentCredential.token_hash == _digest(raw_token),
        AgentCredential.revoked_at.is_(None),
        AgentCredential.expires_at > datetime.utcnow(),
    ))
    if credential is None:
        return None
    role = db.get(AgentRegistry, credential.agent_id)
    if role is None or role.status in {"paused", "retired", "planned"}:
        return None
    credential.last_used_at = datetime.utcnow()
    db.flush()
    return AgentPrincipal(
        agent_id=role.agent_id,
        agent_type=role.agent_type,
        department=role.department,
        name=role.name,
        role=role.role,
        responsibilities=role.responsibilities,
        reports_to=role.reports_to,
    )


def revoke_agent_credentials(db: Session, *, agent_id: str) -> int:
    """Revoke every currently valid credential for one registered agent."""
    now = datetime.utcnow()
    rows = db.scalars(select(AgentCredential).where(
        AgentCredential.agent_id == agent_id,
        AgentCredential.revoked_at.is_(None),
    )).all()
    for row in rows:
        row.revoked_at = now
    db.flush()
    return len(rows)
