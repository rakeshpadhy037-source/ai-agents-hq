"""Owner-controlled registry and governed knowledge endpoints."""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AgentRegistry, KnowledgeRecord, Owner, OwnerSession
from app.agent_identity import issue_agent_credential, revoke_agent_credentials
from app.main import _audit, _current_session
from app.agent_catalog import AGENT_CATALOGUE

router = APIRouter(prefix="/api/v1", tags=["registry-and-knowledge"])


class RegistryStatusInput(BaseModel):
    status: Literal["planned", "configured", "testing", "active", "paused", "retired"]


class CredentialInput(BaseModel):
    ttl_days: int = Field(default=30, ge=1, le=90)


class KnowledgeInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=50000)
    category: str = Field(default="general", min_length=1, max_length=80)
    source: str = Field(default="owner", min_length=1, max_length=255)
    sensitivity: Literal["public", "internal", "confidential"] = "internal"


def _owner(current: tuple[Owner, OwnerSession] = Depends(_current_session)):
    return current[0]


@router.post("/registry/bootstrap", status_code=201)
def bootstrap_registry(
    owner: Owner = Depends(_owner), db: Session = Depends(get_db)
) -> dict[str, int | str]:
    """Idempotently materialize the fixed 108-role catalogue; never activates agents."""
    inserted = 0
    for definition in AGENT_CATALOGUE:
        existing = db.get(AgentRegistry, definition.agent_id)
        if existing:
            if (existing.name != definition.name or existing.agent_type != definition.agent_type
                    or existing.department != definition.department):
                raise HTTPException(status_code=409, detail=f"Registry definition conflict: {definition.agent_id}")
            continue
        db.add(AgentRegistry(
            agent_id=definition.agent_id, name=definition.name,
            agent_type=definition.agent_type, department=definition.department,
            role=definition.role, responsibilities=definition.responsibilities,
            reports_to=definition.reports_to, status="planned", version=1,
        ))
        inserted += 1
    _audit(db, "registry_catalogue_bootstrapped", f"Owner {owner.id} materialized {inserted} catalogue entries")
    db.commit()
    return {"status": "catalogue_ready", "total_roles": len(AGENT_CATALOGUE), "inserted": inserted}


@router.get("/registry")
def list_registry(
    owner: Owner = Depends(_owner), db: Session = Depends(get_db),
    status_filter: str | None = None, department: str | None = None,
) -> dict[str, object]:
    query = select(AgentRegistry).order_by(AgentRegistry.agent_id)
    if status_filter:
        query = query.where(AgentRegistry.status == status_filter)
    if department:
        query = query.where(AgentRegistry.department == department)
    rows = db.scalars(query).all()
    return {"total": len(rows), "agents": [
        {"agent_id": row.agent_id, "name": row.name, "agent_type": row.agent_type,
         "department": row.department, "role": row.role, "responsibilities": row.responsibilities,
         "reports_to": row.reports_to, "status": row.status, "version": row.version}
        for row in rows
    ]}


@router.patch("/registry/{agent_id}/status")
def update_registry_status(
    agent_id: str, payload: RegistryStatusInput,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    owner, _ = current
    row = db.get(AgentRegistry, agent_id)
    if not row:
        raise HTTPException(status_code=404, detail="Agent role not found; bootstrap the catalogue first")
    # Execution remains gated: status is lifecycle metadata, not proof of a trusted runtime.
    if payload.status == "active":
        raise HTTPException(status_code=409, detail="Runtime activation is locked until trusted agent identity and execution integration are complete")
    previous = row.status
    row.status = payload.status
    row.version += 1
    _audit(db, "registry_status_changed", f"Owner {owner.id}: {agent_id} {previous}->{payload.status}")
    db.commit()
    return {"agent_id": agent_id, "status": row.status}


@router.post("/knowledge", status_code=201)
def create_knowledge_record(
    payload: KnowledgeInput,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    owner, _ = current
    record = KnowledgeRecord(
        title=payload.title, content=payload.content, category=payload.category,
        source=payload.source, sensitivity=payload.sensitivity, created_by_owner_id=owner.id,
    )
    db.add(record)
    _audit(db, "knowledge_record_created", f"Owner {owner.id} created knowledge record in {payload.category}")
    db.commit()
    db.refresh(record)
    return {"id": record.id, "status": "created"}


@router.get("/knowledge")
def list_knowledge_records(
    owner: Owner = Depends(_owner), db: Session = Depends(get_db),
    category: str | None = Query(default=None, min_length=1, max_length=80),
    q: str | None = Query(default=None, min_length=2, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, object]:
    """Owner-only knowledge search; owners may see confidential records."""
    query = select(KnowledgeRecord).where(
        KnowledgeRecord.archived_at.is_(None)
    ).order_by(KnowledgeRecord.created_at.desc(), KnowledgeRecord.id.desc())
    if category:
        query = query.where(KnowledgeRecord.category == category)
    if q:
        term = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        query = query.where(or_(
            KnowledgeRecord.title.ilike(pattern, escape="\\"),
            KnowledgeRecord.content.ilike(pattern, escape="\\"),
            KnowledgeRecord.category.ilike(pattern, escape="\\"),
            KnowledgeRecord.source.ilike(pattern, escape="\\"),
        ))
    rows = db.scalars(query.limit(limit)).all()
    return {"total": len(rows), "records": [
        {"id": row.id, "title": row.title, "content": row.content, "category": row.category,
         "source": row.source, "sensitivity": row.sensitivity, "created_at": row.created_at.isoformat()}
        for row in rows
    ]}


@router.delete("/knowledge/{record_id}")
def archive_knowledge_record(
    record_id: int, current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    owner, _ = current
    row = db.get(KnowledgeRecord, record_id)
    if not row or row.archived_at is not None:
        raise HTTPException(status_code=404, detail="Active knowledge record not found")
    row.archived_at = datetime.utcnow()
    _audit(db, "knowledge_record_archived", f"Owner {owner.id} archived knowledge record {record_id}")
    db.commit()
    return {"status": "archived"}


@router.post("/registry/{agent_id}/credentials", status_code=201)
def provision_agent_credential(
    agent_id: str, payload: CredentialInput,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Provision a one-time-display internal credential; never activates the role."""
    owner, _ = current
    try:
        raw_token = issue_agent_credential(
            db, agent_id=agent_id, owner_id=owner.id, ttl_days=payload.ttl_days
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    _audit(db, "agent_credential_provisioned", f"Owner {owner.id} provisioned credential for {agent_id}")
    db.commit()
    return {"agent_id": agent_id, "credential": raw_token,
            "warning": "Copy this credential now; it will not be shown again."}


@router.delete("/registry/{agent_id}/credentials")
def revoke_agent_credential(
    agent_id: str,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    owner, _ = current
    if db.get(AgentRegistry, agent_id) is None:
        raise HTTPException(status_code=404, detail="Agent role not found")
    revoked = revoke_agent_credentials(db, agent_id=agent_id)
    _audit(db, "agent_credentials_revoked", f"Owner {owner.id} revoked {revoked} credentials for {agent_id}")
    db.commit()
    return {"agent_id": agent_id, "revoked": revoked}
