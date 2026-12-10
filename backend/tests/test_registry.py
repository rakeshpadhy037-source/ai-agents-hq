"""Tests for the fixed agent catalogue and owner-governed knowledge store."""
import pytest
from fastapi.testclient import TestClient


from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.config import settings


@pytest.fixture()
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(settings, "bootstrap_secret", "test-only-bootstrap-secret")
    monkeypatch.setattr(settings, "environment", "test")
    monkeypatch.setattr(settings, "secure_cookies", False)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()

from app.agent_catalog import AGENT_CATALOGUE, DEPARTMENTS


def owner_client(client):
    response = client.post(
        "/api/v1/auth/bootstrap",
        json={"email": "owner@example.com", "password": "a-very-long-test-password"},
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    assert response.status_code == 201
    client.headers.update({"X-CSRF-Token": client.cookies["aihq_csrf"]})


def test_catalogue_has_exact_official_structure():
    assert len(AGENT_CATALOGUE) == 108
    assert len({item.agent_id for item in AGENT_CATALOGUE}) == 108
    assert sum(item.agent_type == "commander" for item in AGENT_CATALOGUE) == 1
    assert sum(item.agent_type == "chief_of_staff" for item in AGENT_CATALOGUE) == 1
    assert sum(item.agent_type == "knowledge_manager" for item in AGENT_CATALOGUE) == 1
    assert sum(item.agent_type == "department_manager" for item in AGENT_CATALOGUE) == 15
    assert sum(item.agent_type == "specialist" for item in AGENT_CATALOGUE) == 90
    assert len(DEPARTMENTS) == 15


def test_registry_requires_owner_and_bootstrap_is_idempotent(client):
    assert client.get("/api/v1/registry").status_code == 401
    owner_client(client)
    first = client.post("/api/v1/registry/bootstrap")
    assert first.status_code == 201
    assert first.json()["total_roles"] == 108
    assert first.json()["inserted"] == 108
    second = client.post("/api/v1/registry/bootstrap")
    assert second.status_code == 201
    assert second.json()["inserted"] == 0
    listed = client.get("/api/v1/registry")
    assert listed.status_code == 200
    assert listed.json()["total"] == 108


def test_registry_cannot_mark_agent_active_before_runtime_integration(client):
    owner_client(client)
    client.post("/api/v1/registry/bootstrap")
    response = client.patch("/api/v1/registry/COS-001/status", json={"status": "active"})
    assert response.status_code == 409
    paused = client.patch("/api/v1/registry/COS-001/status", json={"status": "paused"})
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"


def test_owner_can_create_list_and_archive_knowledge(client):
    assert client.post("/api/v1/knowledge", json={
        "title": "Private plan", "content": "Owner-only context"
    }).status_code == 401
    owner_client(client)
    created = client.post("/api/v1/knowledge", json={
        "title": "Platform principles", "content": "Default deny and owner approval.",
        "category": "governance", "sensitivity": "confidential"
    })
    assert created.status_code == 201
    record_id = created.json()["id"]
    listed = client.get("/api/v1/knowledge?category=governance")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["records"][0]["sensitivity"] == "confidential"
    archived = client.delete(f"/api/v1/knowledge/{record_id}")
    assert archived.status_code == 200
    assert client.get("/api/v1/knowledge").json()["total"] == 0


def test_owner_knowledge_search_can_find_confidential_records_and_is_bounded(client):
    owner_client(client)
    for title, sensitivity in [
        ("Private security plan", "confidential"),
        ("Public security checklist", "public"),
    ]:
        response = client.post("/api/v1/knowledge", json={
            "title": title, "content": "Searchable security notes.",
            "category": "security", "sensitivity": sensitivity,
        })
        assert response.status_code == 201

    found = client.get("/api/v1/knowledge?q=private&limit=1")
    assert found.status_code == 200
    assert found.json()["total"] == 1
    assert found.json()["records"][0]["title"] == "Private security plan"
    assert found.json()["records"][0]["sensitivity"] == "confidential"

    no_match = client.get("/api/v1/knowledge?q=not-present")
    assert no_match.status_code == 200
    assert no_match.json()["total"] == 0
    assert client.get("/api/v1/knowledge?limit=101").status_code == 422
    assert client.get("/api/v1/knowledge?q=x").status_code == 422
