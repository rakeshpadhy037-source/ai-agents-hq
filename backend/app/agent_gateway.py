"""Controlled execution gateway for explicitly registered local actions.

This module is an internal runtime boundary, not a public HTTP endpoint.
External side-effect adapters are deliberately blocked until their execution,
idempotency, audit, and approval lifecycle can be guaranteed.
"""
from collections.abc import Callable, Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditEvent
from app.permission_engine import AuthorizationDenied, authorize_action


class GatewayExecutionBlocked(Exception):
    """Raised when an action is not safe to execute through this gateway."""


def execute_local_action(
    db: Session,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    resource: str,
    handler: Callable[[Mapping[str, Any]], Any],
    payload: Mapping[str, Any] | None = None,
    approval_id: str | None = None,
    external_effect: bool = False,
) -> Any:
    """Authorize and execute one registered local-only handler.

    Actor identity must come from a trusted internal agent runtime, never from
    an untrusted client request. Handlers must not perform network, publishing,
    messaging, payment, deployment, deletion, or other external effects.
    """
    if external_effect:
        raise GatewayExecutionBlocked(
            "External side effects are disabled in this foundation build"
        )

    try:
        authorize_action(
            db,
            actor_type=actor_type,
            actor_id=actor_id,
            action=action,
            resource=resource,
            approval_id=approval_id,
        )
        result = handler(payload or {})
        db.add(AuditEvent(
            action="agent_action_succeeded",
            detail=f"{actor_type}:{actor_id} {action} {resource}",
        ))
        db.commit()
        return result
    except AuthorizationDenied:
        # Preserve the denial audit event while ensuring no action ran.
        db.commit()
        raise
    except Exception:
        # Local database effects and a consumed approval roll back together.
        db.rollback()
        db.add(AuditEvent(
            action="agent_action_failed",
            detail=f"{actor_type}:{actor_id} {action} {resource}: handler failure",
        ))
        db.commit()
        raise
