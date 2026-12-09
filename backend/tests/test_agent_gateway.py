"""Tests for the internal local-only agent execution gateway."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent_gateway import GatewayExecutionBlocked, execute_local_action
from app.database import Base
from app.models import AuditEvent, Owner, OwnerApproval, PermissionGrant


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    session = TestingSession()
    session.add(Owner(id=1, email="owner@example.com", password_hash="test-hash"))
    session.add(PermissionGrant(
        actor_type="agent",
        actor_id="agent-007",
        action="summarize",
        resource="document:123",
        granted_by_owner_id=1,
    ))
    session.commit()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_gateway_runs_handler_only_after_exact_grant(db):
    called = []
    result = execute_local_action(
        db,
        actor_type="agent",
        actor_id="agent-007",
        action="summarize",
        resource="document:123",
        payload={"text": "hello"},
        handler=lambda data: called.append(data["text"]) or {"summary": "hello"},
    )
    assert called == ["hello"]
    assert result == {"summary": "hello"}
    assert db.scalar(select(AuditEvent).where(
        AuditEvent.action == "agent_action_succeeded"
    )) is not None


def test_gateway_denies_without_grant_and_never_calls_handler(db):
    called = []
    with pytest.raises(Exception, match="No explicit permission grant"):
        execute_local_action(
            db,
            actor_type="agent",
            actor_id="agent-007",
            action="summarize",
            resource="document:other",
            handler=lambda _: called.append(True),
        )
    assert called == []


def test_gateway_blocks_external_effects_even_with_owner_approval(db):
    db.add(PermissionGrant(
        actor_type="agent", actor_id="agent-007", action="publish",
        resource="post:1", granted_by_owner_id=1,
    ))
    db.add(OwnerApproval(
        id="approval-1", actor_type="agent", actor_id="agent-007",
        action="publish", resource="post:1", approved_by_owner_id=1,
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    ))
    db.commit()
    called = []
    with pytest.raises(GatewayExecutionBlocked):
        execute_local_action(
            db,
            actor_type="agent", actor_id="agent-007",
            action="publish", resource="post:1",
            approval_id="approval-1", external_effect=True,
            handler=lambda _: called.append(True),
        )
    assert called == []


def test_failed_local_handler_rolls_back_consumed_approval(db):
    db.add(PermissionGrant(
        actor_type="agent", actor_id="agent-007", action="delete",
        resource="draft:1", granted_by_owner_id=1,
    ))
    db.add(OwnerApproval(
        id="approval-2", actor_type="agent", actor_id="agent-007",
        action="delete", resource="draft:1", approved_by_owner_id=1,
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    ))
    db.commit()

    def fail(_):
        raise RuntimeError("local handler failed")

    with pytest.raises(RuntimeError):
        execute_local_action(
            db,
            actor_type="agent", actor_id="agent-007",
            action="delete", resource="draft:1",
            approval_id="approval-2", handler=fail,
        )
    approval = db.get(OwnerApproval, "approval-2")
    assert approval.consumed_at is None
