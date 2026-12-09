"""Default-deny authorization and single-use owner approval checks.

Transaction ownership belongs to the caller. This lets the execution gateway
commit authorization, approval consumption, and local action effects together.
"""
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuditEvent, OwnerApproval, PermissionGrant

SENSITIVE_ACTIONS = frozenset({
    "external_send", "publish", "purchase", "payment", "delete",
    "deploy", "permission_change", "account_change", "secret_access",
})


class AuthorizationDenied(Exception):
    """Raised when a grant or required owner approval is missing."""


def authorize_action(
    db: Session,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    resource: str,
    approval_id: str | None = None,
) -> None:
    """Authorize an exact actor/action/resource tuple; deny by default.

    Does not commit. The caller must commit or roll back the surrounding
    transaction. Sensitive approvals are consumed with a conditional UPDATE
    so concurrent/replayed requests cannot both use the same approval.
    """
    now = datetime.utcnow()
    grant = db.scalar(select(PermissionGrant).where(
        PermissionGrant.actor_type == actor_type,
        PermissionGrant.actor_id == actor_id,
        PermissionGrant.action == action,
        PermissionGrant.resource == resource,
        PermissionGrant.revoked_at.is_(None),
    ))
    if grant is None:
        db.add(AuditEvent(
            action="authorization_denied",
            detail=f"{actor_type}:{actor_id} {action} {resource}: no grant",
            created_at=now,
        ))
        db.flush()
        raise AuthorizationDenied("No explicit permission grant")

    if action in SENSITIVE_ACTIONS:
        if not approval_id:
            db.add(AuditEvent(
                action="approval_required",
                detail=f"{actor_type}:{actor_id} {action} {resource}: no approval id",
                created_at=now,
            ))
            db.flush()
            raise AuthorizationDenied("Explicit owner approval is required")
        consumed = db.execute(
            update(OwnerApproval)
            .where(
                OwnerApproval.id == approval_id,
                OwnerApproval.actor_type == actor_type,
                OwnerApproval.actor_id == actor_id,
                OwnerApproval.action == action,
                OwnerApproval.resource == resource,
                OwnerApproval.consumed_at.is_(None),
                OwnerApproval.expires_at > now,
            )
            .values(consumed_at=now)
        )
        if consumed.rowcount != 1:
            db.add(AuditEvent(
                action="approval_rejected",
                detail=f"{actor_type}:{actor_id} {action} {resource}: invalid, expired, mismatched, or replayed",
                created_at=now,
            ))
            db.flush()
            raise AuthorizationDenied(
                "A valid, unused, matching owner approval is required"
            )

    db.add(AuditEvent(
        action="authorization_allowed",
        detail=f"{actor_type}:{actor_id} {action} {resource}",
        created_at=now,
    ))
    db.flush()
