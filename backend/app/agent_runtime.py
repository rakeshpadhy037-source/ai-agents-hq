"""Authenticated agent task queue; no arbitrary code or external side effects."""
from datetime import datetime, timedelta
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.agent_identity import AgentPrincipal, authenticate_agent_credential
from app.database import get_db
from app.models import AgentRegistry, AgentTask, AuditEvent, KnowledgeRecord, Owner, OwnerSession
from app.main import _current_session

router = APIRouter(prefix="/api/v1", tags=["agent-runtime"])


def require_agent(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AgentPrincipal:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Agent bearer credential required")
    token = authorization[7:].strip()
    principal = authenticate_agent_credential(db, token)
    if principal is None:
        db.rollback()
        raise HTTPException(status_code=401, detail="Agent credential is invalid, expired, revoked, or inactive")
    db.commit()
    return principal


class TaskCreateInput(BaseModel):
    agent_id: str = Field(min_length=1, max_length=16)
    title: str = Field(min_length=1, max_length=200)
    input_text: str = Field(min_length=1, max_length=50000)


class TaskCompleteInput(BaseModel):
    result_text: str = Field(min_length=1, max_length=50000)


class TaskFailInput(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


@router.get("/monitoring/summary")
def monitoring_summary(
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    agent_rows = db.execute(
        select(AgentRegistry.status, func.count()).group_by(AgentRegistry.status)
    ).all()
    task_rows = db.execute(
        select(AgentTask.status, func.count()).group_by(AgentTask.status)
    ).all()
    since = datetime.utcnow() - timedelta(hours=24)
    recent_events = db.scalar(select(func.count()).select_from(AuditEvent).where(
        AuditEvent.created_at >= since
    )) or 0
    return {
        "agent_status": {status: count for status, count in agent_rows},
        "task_status": {status: count for status, count in task_rows},
        "audit_events_last_24h": recent_events,
    }


@router.get("/audit-events")
def list_audit_events(
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
    limit: int = 100,
) -> dict[str, object]:
    safe_limit = max(1, min(limit, 200))
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(safe_limit)).all()
    return {"total": len(rows), "events": [
        {"id": row.id, "action": row.action, "detail": row.detail,
         "created_at": row.created_at.isoformat()}
        for row in rows
    ]}


@router.post("/tasks", status_code=201)
def create_task(
    payload: TaskCreateInput,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    owner, _ = current
    role = db.get(AgentRegistry, payload.agent_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Agent role not found")
    if role.status not in {"configured", "testing", "active"}:
        raise HTTPException(status_code=409, detail="Agent must be configured and not paused before receiving tasks")
    task = AgentTask(
        id=str(uuid4()), title=payload.title, input_text=payload.input_text,
        assigned_agent_id=role.agent_id, created_by_owner_id=owner.id,
        status="pending",
    )
    db.add(task)
    db.add(AuditEvent(action="agent_task_created", detail=f"Owner {owner.id} assigned task {task.id} to {role.agent_id}"))
    db.commit()
    return {"task_id": task.id, "status": task.status}


@router.get("/tasks")
def list_tasks(
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    rows = db.scalars(select(AgentTask).order_by(AgentTask.created_at.desc()).limit(200)).all()
    return {"total": len(rows), "tasks": [
        {"task_id": row.id, "title": row.title, "agent_id": row.assigned_agent_id,
         "parent_task_id": row.parent_task_id, "created_by_agent_id": row.created_by_agent_id,
         "status": row.status, "result_text": row.result_text,
         "failure_reason": row.failure_reason, "created_at": row.created_at.isoformat(),
         "claimed_at": row.claimed_at.isoformat() if row.claimed_at else None,
         "lease_expires_at": row.lease_expires_at.isoformat() if row.lease_expires_at else None,
         "attempt_count": row.attempt_count, "max_attempts": row.max_attempts,
         "completed_at": row.completed_at.isoformat() if row.completed_at else None}
        for row in rows
    ]}




@router.post("/tasks/{task_id}/cancel")
def cancel_task(
    task_id: str,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    owner, _ = current
    task = db.get(AgentTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    now = datetime.utcnow()
    changed = db.execute(update(AgentTask).where(
        AgentTask.id == task_id,
        AgentTask.status.in_({"pending", "claimed"}),
    ).values(status="cancelled", completed_at=now))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Only pending or claimed tasks can be cancelled")

    # Owner cancellation cascades through the task tree so no delegated child
    # remains claimable after its parent has been stopped.
    frontier = [task_id]
    cancelled_descendants = 0
    while frontier:
        child_ids = db.scalars(select(AgentTask.id).where(
            AgentTask.parent_task_id.in_(frontier)
        )).all()
        if not child_ids:
            break
        child_update = db.execute(update(AgentTask).where(
            AgentTask.id.in_(child_ids),
            AgentTask.status.in_({"pending", "claimed"}),
        ).values(status="cancelled", completed_at=now))
        cancelled_descendants += max(child_update.rowcount, 0)
        frontier = child_ids

    db.add(AuditEvent(
        action="agent_task_cancelled",
        detail=f"Owner {owner.id} cancelled task {task_id} and {cancelled_descendants} pending/claimed descendants",
    ))
    db.commit()
    return {"task_id": task_id, "status": "cancelled",
            "cancelled_descendants": cancelled_descendants}


@router.get("/agent-runtime/identity")
def agent_identity(principal: AgentPrincipal = Depends(require_agent)) -> dict[str, str]:
    return {
        "agent_id": principal.agent_id,
        "agent_type": principal.agent_type,
        "department": principal.department,
        "name": principal.name,
        "role": principal.role,
        "responsibilities": principal.responsibilities,
        "reports_to": principal.reports_to,
    }


@router.get("/agent-runtime/coordination/{parent_task_id}")
def chief_of_staff_coordination(
    parent_task_id: str,
    principal: AgentPrincipal = Depends(require_agent),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Let the Chief of Staff inspect only its actively leased task and direct child work."""
    if principal.agent_id != "COS-001" or principal.agent_type != "chief_of_staff":
        raise HTTPException(status_code=403, detail="Chief of Staff role required")
    now = datetime.utcnow()
    parent = db.get(AgentTask, parent_task_id)
    if (parent is None or parent.assigned_agent_id != "COS-001"
            or parent.status != "claimed" or parent.lease_expires_at is None
            or parent.lease_expires_at <= now):
        raise HTTPException(status_code=404, detail="Actively leased Chief of Staff task not found")
    children = db.scalars(
        select(AgentTask).where(
            AgentTask.parent_task_id == parent.id,
            AgentTask.created_by_owner_id == parent.created_by_owner_id,
        ).order_by(AgentTask.created_at, AgentTask.id).limit(100)
    ).all()
    db.add(AuditEvent(
        action="chief_of_staff_coordination_viewed",
        detail=f"COS-001 inspected {len(children)} direct child tasks under {parent.id}",
    ))
    db.commit()
    return {
        "parent_task_id": parent.id,
        "parent_status": parent.status,
        "direct_reports": [
            {
                "task_id": child.id,
                "agent_id": child.assigned_agent_id,
                "title": child.title,
                "status": child.status,
                "result_text": child.result_text,
                "failure_reason": child.failure_reason,
                "attempt_count": child.attempt_count,
                "max_attempts": child.max_attempts,
            }
            for child in children
        ],
        "counts": {
            "total": len(children),
            "completed": sum(child.status == "completed" for child in children),
            "failed": sum(child.status == "failed" for child in children),
            "open": sum(child.status not in {"completed", "failed", "cancelled"} for child in children),
        },
        "delegation_policy": "Existing task delegation endpoint enforces canonical direct reports only.",
    }


@router.get("/agent-runtime/knowledge")
def knowledge_manager_read(
    category: str | None = Query(default=None, min_length=1, max_length=80),
    q: str | None = Query(default=None, min_length=2, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
    principal: AgentPrincipal = Depends(require_agent),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Read-only lexical knowledge search for the Knowledge Manager role."""
    if principal.agent_id != "KMM-001" or principal.agent_type != "knowledge_manager":
        raise HTTPException(status_code=403, detail="Knowledge Manager role required")
    query = select(KnowledgeRecord).where(
        KnowledgeRecord.archived_at.is_(None),
        KnowledgeRecord.sensitivity.in_({"public", "internal"}),
    ).order_by(KnowledgeRecord.created_at.desc(), KnowledgeRecord.id.desc())
    if category:
        query = query.where(KnowledgeRecord.category == category)
    if q:
        # Treat SQL wildcard characters as literal search text, not user-controlled patterns.
        term = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        query = query.where(or_(
            KnowledgeRecord.title.ilike(pattern, escape="\\"),
            KnowledgeRecord.content.ilike(pattern, escape="\\"),
            KnowledgeRecord.category.ilike(pattern, escape="\\"),
            KnowledgeRecord.source.ilike(pattern, escape="\\"),
        ))
    rows = db.scalars(query.limit(limit)).all()
    db.add(AuditEvent(
        action="knowledge_manager_read",
        detail=f"KMM-001 read {len(rows)} non-confidential knowledge records; lexical_query={bool(q)}",
    ))
    db.commit()
    return {
        "total": len(rows),
        "access": "read_only_non_confidential",
        "search_mode": "lexical" if q else "recent",
        "records": [
            {
                "id": row.id,
                "title": row.title,
                "content": row.content,
                "category": row.category,
                "source": row.source,
                "sensitivity": row.sensitivity,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
    }


@router.post("/agent-runtime/tasks/{parent_task_id}/delegate", status_code=201)
def delegate_task(
    parent_task_id: str,
    payload: TaskCreateInput,
    principal: AgentPrincipal = Depends(require_agent),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    parent = db.get(AgentTask, parent_task_id)
    if parent is None or parent.assigned_agent_id != principal.agent_id:
        raise HTTPException(status_code=404, detail="Parent task not found for this agent")
    if parent.status != "claimed" or parent.lease_expires_at is None or parent.lease_expires_at <= datetime.utcnow():
        raise HTTPException(status_code=409, detail="Agent must hold an active lease on the parent task before delegating")
    target = db.get(AgentRegistry, payload.agent_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target agent role not found")
    if target.reports_to != principal.agent_id:
        raise HTTPException(status_code=403, detail="Tasks may only be delegated to direct reports")
    if target.status not in {"configured", "testing", "active"}:
        raise HTTPException(status_code=409, detail="Target agent must have a provisioned credential and be enabled")
    child = AgentTask(
        id=str(uuid4()), title=payload.title, input_text=payload.input_text,
        assigned_agent_id=target.agent_id, parent_task_id=parent.id,
        created_by_agent_id=principal.agent_id,
        created_by_owner_id=parent.created_by_owner_id, status="pending",
    )
    db.add(child)
    db.add(AuditEvent(action="agent_task_delegated", detail=f"{principal.agent_id} delegated task {child.id} to {target.agent_id} under {parent.id}"))
    db.commit()
    return {"task_id": child.id, "parent_task_id": parent.id, "status": child.status}


@router.post("/agent-runtime/tasks/claim")
def claim_task(
    principal: AgentPrincipal = Depends(require_agent),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    now = datetime.utcnow()
    # Recover expired leases for this agent, with a strict retry ceiling.
    expired = db.scalars(select(AgentTask).where(
        AgentTask.assigned_agent_id == principal.agent_id,
        AgentTask.status == "claimed",
        AgentTask.lease_expires_at.is_not(None),
        AgentTask.lease_expires_at <= now,
    ).order_by(AgentTask.created_at).limit(50)).all()
    for stale in expired:
        if stale.attempt_count < stale.max_attempts:
            stale.status = "pending"
            stale.claimed_at = None
            stale.lease_expires_at = None
            stale.failure_reason = "Previous worker lease expired; task returned to queue."
            db.add(AuditEvent(action="agent_task_lease_recovered",
                              detail=f"Expired lease recovered for task {stale.id} (attempt {stale.attempt_count}/{stale.max_attempts})"))
        else:
            stale.status = "failed"
            stale.lease_expires_at = None
            stale.completed_at = now
            stale.failure_reason = "Worker lease expired after maximum attempts."
            db.add(AuditEvent(action="agent_task_lease_exhausted",
                              detail=f"Task {stale.id} exhausted {stale.max_attempts} worker attempts"))
    db.flush()
    task = db.scalar(select(AgentTask).where(
        AgentTask.assigned_agent_id == principal.agent_id,
        AgentTask.status == "pending",
    ).order_by(AgentTask.created_at).limit(1))
    if task is None:
        # Persist any lease recovery/exhaustion changes even when no work is available.
        db.commit()
        return {"task": None}
    now = datetime.utcnow()
    claimed = db.execute(update(AgentTask).where(
        AgentTask.id == task.id, AgentTask.status == "pending",
    ).values(status="claimed", claimed_at=now, lease_expires_at=now + timedelta(minutes=5),
             attempt_count=AgentTask.attempt_count + 1))
    if claimed.rowcount != 1:
        db.rollback()
        return {"task": None}
    db.add(AuditEvent(action="agent_task_claimed", detail=f"{principal.agent_id} claimed task {task.id}"))
    db.commit()
    db.refresh(task)
    return {"task": {"task_id": task.id, "title": task.title, "input_text": task.input_text,
                     "status": task.status, "attempt_count": task.attempt_count,
                     "lease_expires_at": task.lease_expires_at.isoformat() if task.lease_expires_at else None}}


@router.post("/agent-runtime/tasks/{task_id}/heartbeat")
def heartbeat_task(
    task_id: str,
    principal: AgentPrincipal = Depends(require_agent),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    now = datetime.utcnow()
    changed = db.execute(update(AgentTask).where(
        AgentTask.id == task_id,
        AgentTask.assigned_agent_id == principal.agent_id,
        AgentTask.status == "claimed",
        AgentTask.lease_expires_at > now,
    ).values(lease_expires_at=now + timedelta(minutes=5)))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Task is not actively leased to this agent")
    db.commit()
    return {"task_id": task_id, "lease_expires_at": (now + timedelta(minutes=5)).isoformat()}


@router.post("/agent-runtime/tasks/{task_id}/complete")
def complete_task(
    task_id: str, payload: TaskCompleteInput,
    principal: AgentPrincipal = Depends(require_agent),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    task = db.get(AgentTask, task_id)
    if task is None or task.assigned_agent_id != principal.agent_id:
        raise HTTPException(status_code=404, detail="Task not found for this agent")
    open_children = db.scalar(select(func.count()).select_from(AgentTask).where(
        AgentTask.parent_task_id == task_id,
        AgentTask.status.notin_({"completed", "cancelled"}),
    )) or 0
    if open_children:
        raise HTTPException(status_code=409, detail="Complete or resolve all delegated tasks before completing the parent")
    now = datetime.utcnow()
    changed = db.execute(update(AgentTask).where(
        AgentTask.id == task_id,
        AgentTask.assigned_agent_id == principal.agent_id,
        AgentTask.status == "claimed",
        AgentTask.lease_expires_at > now,
    ).values(status="completed", result_text=payload.result_text, completed_at=now, lease_expires_at=None))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Only a claimed task can be completed")
    db.add(AuditEvent(action="agent_task_completed", detail=f"{principal.agent_id} completed task {task.id}"))
    db.commit()
    return {"task_id": task.id, "status": "completed"}


@router.post("/agent-runtime/tasks/{task_id}/fail")
def fail_task(
    task_id: str, payload: TaskFailInput,
    principal: AgentPrincipal = Depends(require_agent),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    task = db.get(AgentTask, task_id)
    if task is None or task.assigned_agent_id != principal.agent_id:
        raise HTTPException(status_code=404, detail="Task not found for this agent")
    now = datetime.utcnow()
    changed = db.execute(update(AgentTask).where(
        AgentTask.id == task_id,
        AgentTask.assigned_agent_id == principal.agent_id,
        AgentTask.status == "claimed",
        AgentTask.lease_expires_at > now,
    ).values(status="failed", failure_reason=payload.reason, completed_at=now, lease_expires_at=None))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Only a claimed task can be marked failed")
    db.add(AuditEvent(action="agent_task_failed", detail=f"{principal.agent_id} failed task {task.id}: {payload.reason[:200]}"))
    db.commit()
    return {"task_id": task.id, "status": "failed"}


class CommanderPlanInput(BaseModel):
    goal: str = Field(min_length=10, max_length=10000)


def _build_commander_plan(goal: str, db: Session) -> dict[str, object]:
    """Create a deterministic, non-executing plan draft from the canonical registry."""
    normalized = goal.casefold()
    routing = [
        (("security", "permission", "auth", "authentication", "credential", "privacy", "threat"), "Security & Risk"),
        (("build", "code", "api", "database", "mobile", "app", "bug", "test"), "Engineering"),
        (("research", "market", "competitor", "trend", "analyse", "analyze"), "Research & Intelligence"),
        (("budget", "cost", "revenue", "earning", "finance", "payment"), "Finance"),
        (("brand", "marketing", "campaign", "social media", "audience"), "Marketing"),
        (("design", "ux", "ui", "interface", "accessibility"), "Design & UX"),
        (("legal", "compliance", "policy", "regulation"), "Legal & Compliance"),
    ]
    selected_department = next(
        (
            department
            for keywords, department in routing
            if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", normalized) for word in keywords)
        ),
        None,
    )
    manager = None
    if selected_department:
        manager = db.scalar(select(AgentRegistry).where(
            AgentRegistry.agent_type == "department_manager",
            AgentRegistry.department == selected_department,
        ))
    chief = db.get(AgentRegistry, "COS-001")
    coordinator = manager if manager and manager.status in {"configured", "testing", "active"} else chief
    steps = [
        {"step": 1, "name": "Scope and acceptance criteria", "owner": "CMD-001",
         "detail": "Break the goal into bounded deliverables and identify missing inputs."},
        {"step": 2, "name": "Coordinate specialist work",
         "owner": coordinator.agent_id if coordinator and coordinator.status in {"configured", "testing", "active"} else None,
         "detail": "Route suitable work through the configured reporting hierarchy; do not bypass direct reports."},
        {"step": 3, "name": "Review and consolidate", "owner": "CMD-001",
         "detail": "Check evidence, unresolved risks, and completion criteria before reporting to the owner."},
    ]
    return {
        "plan_version": 1,
        "planning_mode": "deterministic_draft",
        "autonomous_reasoning": False,
        "goal": goal,
        "suggested_department": selected_department,
        "steps": steps,
        "guardrails": [
            "This is a draft plan, not proof that any agent has executed work.",
            "No external messages, publishing, purchases, payments, deployments, or account changes.",
            "Sensitive actions require explicit owner permission and a matching time-limited approval.",
            "Only configured agents may receive tasks; delegation must follow direct-report relationships.",
        ],
    }


@router.post("/commander/plan", status_code=201)
def create_commander_plan(
    payload: CommanderPlanInput,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Draft a bounded plan and queue it for the configured Commander; never executes it."""
    owner, _ = current
    commander = db.get(AgentRegistry, "CMD-001")
    if commander is None:
        raise HTTPException(status_code=409, detail="Bootstrap the canonical agent registry first")
    if commander.status not in {"configured", "testing", "active"}:
        raise HTTPException(status_code=409, detail="Configure the AI Commander credential before queueing plans")
    goal = payload.goal.strip()
    if len(goal) < 10:
        raise HTTPException(status_code=422, detail="Goal must contain at least 10 non-whitespace characters")
    plan = _build_commander_plan(goal, db)
    serialized = __import__("json").dumps(plan, ensure_ascii=False, separators=(",", ":"))
    task = AgentTask(
        id=str(uuid4()),
        title=("Plan: " + goal)[:200],
        input_text="Owner-approved planning request. Review this deterministic draft and return a refined plan; do not execute external side effects.\n" + serialized,
        assigned_agent_id="CMD-001",
        created_by_owner_id=owner.id,
        status="pending",
    )
    db.add(task)
    db.add(AuditEvent(
        action="commander_plan_queued",
        detail=f"Owner {owner.id} queued deterministic plan task {task.id} for CMD-001",
    ))
    db.commit()
    return {"task_id": task.id, "status": "queued_for_commander",
            "plan": plan, "execution_started": False}


@router.get("/commander/plans/{task_id}")
def get_commander_plan(
    task_id: str,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return the lifecycle and result of an owner's Commander planning task."""
    owner, _ = current
    task = db.get(AgentTask, task_id)
    prefix = "Owner-approved planning request. Review this deterministic draft and return a refined plan; do not execute external side effects.\n"
    if (task is None or task.assigned_agent_id != "CMD-001"
            or task.created_by_owner_id != owner.id or not task.input_text.startswith(prefix)):
        raise HTTPException(status_code=404, detail="Commander plan not found")
    draft = None
    if task.input_text.startswith(prefix):
        try:
            draft = __import__("json").loads(task.input_text[len(prefix):])
        except (ValueError, TypeError):
            draft = None
    return {
        "task_id": task.id,
        "status": task.status,
        "plan": draft,
        "result_text": task.result_text,
        "failure_reason": task.failure_reason,
        "attempt_count": task.attempt_count,
        "max_attempts": task.max_attempts,
        "created_at": task.created_at.isoformat(),
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }



@router.get("/commander/plans/{task_id}/workflow")
def get_commander_plan_workflow(
    task_id: str,
    current: tuple[Owner, OwnerSession] = Depends(_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return an owner-scoped delegation tree and deterministic result roll-up."""
    owner, _ = current
    root = db.get(AgentTask, task_id)
    prefix = "Owner-approved planning request. Review this deterministic draft and return a refined plan; do not execute external side effects.\n"
    if (root is None or root.assigned_agent_id != "CMD-001"
            or root.created_by_owner_id != owner.id or not root.input_text.startswith(prefix)):
        raise HTTPException(status_code=404, detail="Commander plan not found")

    visited: set[str] = set()
    completed_outputs: list[dict[str, str]] = []
    failed_tasks: list[dict[str, str]] = []
    open_tasks: list[dict[str, str]] = []
    node_count = 0

    def build_node(task: AgentTask, depth: int = 0) -> dict[str, object]:
        nonlocal node_count
        if task.id in visited or depth > 12 or node_count >= 250:
            return {"task_id": task.id, "agent_id": task.assigned_agent_id,
                    "title": task.title, "status": task.status, "truncated": True,
                    "children": []}
        visited.add(task.id)
        node_count += 1
        node = {
            "task_id": task.id,
            "agent_id": task.assigned_agent_id,
            "title": task.title,
            "status": task.status,
            "result_text": task.result_text,
            "failure_reason": task.failure_reason,
            "attempt_count": task.attempt_count,
            "max_attempts": task.max_attempts,
            "children": [],
        }
        summary = {"task_id": task.id, "agent_id": task.assigned_agent_id,
                   "title": task.title}
        if task.status == "completed" and task.result_text:
            completed_outputs.append({**summary, "result_text": task.result_text})
        elif task.status == "failed":
            failed_tasks.append({**summary, "reason": task.failure_reason or "Task failed"})
        elif task.status not in {"cancelled", "completed"}:
            open_tasks.append({**summary, "status": task.status})
        children = db.scalars(
            select(AgentTask).where(AgentTask.parent_task_id == task.id)
            .order_by(AgentTask.created_at, AgentTask.id).limit(251)
        ).all()
        node["children"] = [build_node(child, depth + 1) for child in children[:250]]
        return node

    tree = build_node(root)
    if failed_tasks:
        workflow_status = "needs_attention"
    elif open_tasks:
        workflow_status = "in_progress"
    elif root.status == "completed":
        workflow_status = "completed"
    else:
        workflow_status = root.status

    return {
        "task_id": root.id,
        "workflow_status": workflow_status,
        "tree": tree,
        "consolidated_results": {
            "completed_outputs": completed_outputs,
            "failed_tasks": failed_tasks,
            "open_tasks": open_tasks,
            "counts": {
                "completed": len(completed_outputs),
                "failed": len(failed_tasks),
                "open": len(open_tasks),
                "nodes_included": node_count,
            },
            "is_final": workflow_status == "completed",
            "note": "Deterministic roll-up of recorded task results; no AI-generated synthesis is claimed.",
        },
    }
