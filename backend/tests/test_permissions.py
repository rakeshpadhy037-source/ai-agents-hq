"""Tests for default-deny grants and owner-approved sensitive actions."""
from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Owner, OwnerApproval, PermissionGrant
from app.permission_engine import AuthorizationDenied, authorize_action


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    session = TestingSession()
    session.add(Owner(id=1, email="owner@example.com", password_hash="test-hash"))
    session.commit()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def add_grant(db, action="read_data", resource="records:own"):
    grant = PermissionGrant(actor_type="agent", actor_id="agent-007", action=action,
                            resource=resource, granted_by_owner_id=1)
    db.add(grant)
    db.commit()
    return grant


def test_default_deny_when_no_grant_exists(db):
    with pytest.raises(AuthorizationDenied, match="No explicit permission"):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="read_data", resource="records:own")


def test_exact_grant_allows_non_sensitive_action(db):
    add_grant(db)
    authorize_action(db, actor_type="agent", actor_id="agent-007",
                     action="read_data", resource="records:own")


def test_grant_does_not_allow_different_resource_or_actor(db):
    add_grant(db)
    with pytest.raises(AuthorizationDenied):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="read_data", resource="records:all")
    with pytest.raises(AuthorizationDenied):
        authorize_action(db, actor_type="agent", actor_id="agent-008",
                         action="read_data", resource="records:own")


def test_sensitive_action_needs_owner_approval_even_with_grant(db):
    add_grant(db, action="publish", resource="post:123")
    with pytest.raises(AuthorizationDenied, match="owner approval"):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="publish", resource="post:123")


def test_matching_approval_is_single_use(db):
    add_grant(db, action="external_send", resource="email:customer-1")
    approval = OwnerApproval(
        id="approval-123", actor_type="agent", actor_id="agent-007",
        action="external_send", resource="email:customer-1",
        approved_by_owner_id=1, expires_at=datetime.utcnow() + timedelta(minutes=5),
    )
    db.add(approval)
    db.commit()
    authorize_action(db, actor_type="agent", actor_id="agent-007",
                     action="external_send", resource="email:customer-1",
                     approval_id="approval-123")
    with pytest.raises(AuthorizationDenied):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="external_send", resource="email:customer-1",
                         approval_id="approval-123")


def test_approval_cannot_be_used_for_another_actor_or_resource(db):
    add_grant(db, action="delete", resource="file:abc")
    db.add(OwnerApproval(
        id="approval-456", actor_type="agent", actor_id="agent-007",
        action="delete", resource="file:abc", approved_by_owner_id=1,
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    ))
    db.commit()
    with pytest.raises(AuthorizationDenied):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="delete", resource="file:other",
                         approval_id="approval-456")


def test_expired_approval_is_rejected(db):
    add_grant(db, action="deploy", resource="environment:staging")
    db.add(OwnerApproval(
        id="approval-expired", actor_type="agent", actor_id="agent-007",
        action="deploy", resource="environment:staging", approved_by_owner_id=1,
        expires_at=datetime.utcnow() - timedelta(seconds=1),
    ))
    db.commit()
    with pytest.raises(AuthorizationDenied):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="deploy", resource="environment:staging",
                         approval_id="approval-expired")

def test_revoked_grant_cannot_authorize_action(db):
    grant = add_grant(db)
    grant.revoked_at = datetime.utcnow()
    db.commit()

    with pytest.raises(AuthorizationDenied, match="No explicit permission"):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="read_data", resource="records:own")


def test_approval_cannot_be_used_for_a_different_action(db):
    add_grant(db, action="external_send", resource="email:customer-2")
    db.add(OwnerApproval(
        id="approval-wrong-action", actor_type="agent", actor_id="agent-007",
        action="delete", resource="email:customer-2", approved_by_owner_id=1,
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    ))
    db.commit()

    with pytest.raises(AuthorizationDenied, match="valid, unused, matching owner approval"):
        authorize_action(db, actor_type="agent", actor_id="agent-007",
                         action="external_send", resource="email:customer-2",
                         approval_id="approval-wrong-action")
