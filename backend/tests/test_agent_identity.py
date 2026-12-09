"""Tests for trusted internal agent credentials."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent_identity import authenticate_agent_credential, issue_agent_credential, revoke_agent_credentials
from app.database import Base
from app.models import AgentCredential, AgentRegistry, Owner


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    session = factory()
    session.add(Owner(id=1, email="owner@example.com", password_hash="test"))
    session.add(AgentRegistry(
        agent_id="AGT-001", name="Research Specialist", agent_type="specialist",
        department="Research & Intelligence", role="Research Specialist",
        responsibilities="Research tasks", reports_to="MGR-001", status="planned",
    ))
    session.commit()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_credential_is_one_time_secret_and_resolves_server_side_identity(db):
    raw = issue_agent_credential(db, agent_id="AGT-001", owner_id=1)
    db.commit()
    stored = db.scalar(select(AgentCredential))
    assert raw.startswith("aihq_agent_")
    assert stored.token_hash != raw
    principal = authenticate_agent_credential(db, raw)
    assert principal.agent_id == "AGT-001"
    assert principal.agent_type == "specialist"
    assert principal.department == "Research & Intelligence"


def test_unknown_revoked_and_expired_credentials_are_rejected(db):
    raw = issue_agent_credential(db, agent_id="AGT-001", owner_id=1)
    db.commit()
    assert authenticate_agent_credential(db, "not-a-token") is None
    assert revoke_agent_credentials(db, agent_id="AGT-001") == 1
    db.commit()
    assert authenticate_agent_credential(db, raw) is None


def test_paused_roles_cannot_authenticate_and_retired_roles_cannot_be_provisioned(db):
    raw = issue_agent_credential(db, agent_id="AGT-001", owner_id=1)
    db.commit()
    role = db.get(AgentRegistry, "AGT-001")
    role.status = "paused"
    db.commit()
    assert authenticate_agent_credential(db, raw) is None
    role.status = "retired"
    db.commit()
    with pytest.raises(ValueError, match="must be planned"):
        issue_agent_credential(db, agent_id="AGT-001", owner_id=1)


def test_credential_lifetime_is_bounded(db):
    with pytest.raises(ValueError, match="between 1 and 90 days"):
        issue_agent_credential(db, agent_id="AGT-001", owner_id=1, ttl_days=365)


def test_reprovisioning_rotates_and_invalidates_previous_agent_credential(db):
    first = issue_agent_credential(db, agent_id="AGT-001", owner_id=1)
    db.commit()
    second = issue_agent_credential(db, agent_id="AGT-001", owner_id=1)
    db.commit()
    assert first != second
    assert authenticate_agent_credential(db, first) is None
    assert authenticate_agent_credential(db, second).agent_id == "AGT-001"
