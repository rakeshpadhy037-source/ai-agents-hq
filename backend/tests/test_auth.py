"""End-to-end tests for the owner authentication lifecycle."""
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
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSession()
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


def test_owner_bootstrap_is_one_time_and_creates_authenticated_session(client):
    payload = {"email": "owner@example.com", "password": "a-very-long-test-password"}
    headers = {"X-Bootstrap-Secret": "test-only-bootstrap-secret"}

    first = client.post("/api/v1/auth/bootstrap", json=payload, headers=headers)
    assert first.status_code == 201
    assert first.json()["status"] == "owner_initialized"
    assert client.cookies.get("aihq_session")
    assert client.get("/api/v1/auth/me").json() == {
        "email": "owner@example.com",
        "role": "owner",
    }

    second = client.post("/api/v1/auth/bootstrap", json=payload, headers=headers)
    assert second.status_code == 409


def test_bootstrap_requires_secret(client):
    response = client.post(
        "/api/v1/auth/bootstrap",
        json={"email": "owner@example.com", "password": "a-very-long-test-password"},
    )
    assert response.status_code == 403


def test_login_and_csrf_protected_logout_revoke_session(client):
    payload = {"email": "owner@example.com", "password": "a-very-long-test-password"}
    client.post(
        "/api/v1/auth/bootstrap",
        json=payload,
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": client.cookies["aihq_csrf"]})
    assert client.get("/api/v1/auth/me").status_code == 401

    login = client.post("/api/v1/auth/login", json=payload)
    assert login.status_code == 200
    csrf = client.cookies["aihq_csrf"]
    logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_invalid_login_does_not_authenticate(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "incorrect-password"},
    )
    assert response.status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401




def test_owner_login_normalizes_email_case(client):
    payload = {"email": "owner@example.com", "password": "a-very-long-test-password"}
    client.post(
        "/api/v1/auth/bootstrap",
        json=payload,
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )

    login = client.post("/api/v1/auth/login", json={
        "email": "OWNER@EXAMPLE.COM",
        "password": payload["password"],
    })

    assert login.status_code == 200
    assert client.get("/api/v1/auth/me").json() == {
        "email": "owner@example.com",
        "role": "owner",
    }

def test_owner_console_is_served_from_same_origin(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "AI AGENTS HQ" in response.text
    assert "Owner sign in" in response.text


def test_owner_permission_and_approval_lists_are_protected(client):
    assert client.get("/api/v1/permissions/grants").status_code == 401
    assert client.get("/api/v1/permissions/approvals").status_code == 401
    client.post(
        "/api/v1/auth/bootstrap",
        json={"email": "owner@example.com", "password": "a-very-long-test-password"},
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    client.headers.update({"X-CSRF-Token": client.cookies["aihq_csrf"]})
    grant = client.post("/api/v1/permissions/grants", json={
        "actor_type": "agent", "actor_id": "COS-001",
        "action": "summarize", "resource": "document:123",
    })
    assert grant.status_code == 201
    duplicate_grant = client.post("/api/v1/permissions/grants", json={
        "actor_type": "agent", "actor_id": "COS-001",
        "action": "summarize", "resource": "document:123",
    })
    assert duplicate_grant.status_code == 409
    approval = client.post("/api/v1/permissions/approvals", json={
        "actor_type": "agent", "actor_id": "COS-001",
        "action": "publish", "resource": "post:123", "expires_in_minutes": 5,
    })
    assert approval.status_code == 201
    grants = client.get("/api/v1/permissions/grants")
    approvals = client.get("/api/v1/permissions/approvals")
    assert grants.json()["total"] == 1
    assert grants.json()["grants"][0]["action"] == "summarize"
    assert approvals.json()["total"] == 1
    assert approvals.json()["approvals"][0]["status"] == "available"


def test_owner_login_throttles_repeated_failures(client):
    for _ in range(4):
        response = client.post("/api/v1/auth/login", json={
            "email": "unknown@example.com", "password": "incorrect-password"
        })
        assert response.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={
        "email": "unknown@example.com", "password": "incorrect-password"
    })
    assert blocked.status_code == 429
    assert blocked.headers.get("retry-after") == "900"
    another = client.post("/api/v1/auth/login", json={
        "email": "unknown@example.com", "password": "another-password"
    })
    assert another.status_code == 429


def test_successful_owner_login_clears_failed_attempt_counter(client):
    payload = {"email": "owner@example.com", "password": "a-very-long-test-password"}
    client.post(
        "/api/v1/auth/bootstrap", json=payload,
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    for _ in range(4):
        assert client.post("/api/v1/auth/login", json={
            "email": payload["email"], "password": "wrong-password"
        }).status_code == 401
    assert client.post("/api/v1/auth/login", json=payload).status_code == 200
    for _ in range(4):
        assert client.post("/api/v1/auth/login", json={
            "email": payload["email"], "password": "wrong-password"
        }).status_code == 401


def test_owner_state_changes_require_matching_csrf_cookie_and_header(client):
    client.post(
        "/api/v1/auth/bootstrap",
        json={"email": "owner@example.com", "password": "a-very-long-test-password"},
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    client.headers.update({"X-CSRF-Token": client.cookies["aihq_csrf"]})
    missing = client.post("/api/v1/registry/bootstrap", headers={"X-CSRF-Token": ""})
    assert missing.status_code == 403
    invalid = client.post("/api/v1/registry/bootstrap", headers={"X-CSRF-Token": "not-the-token"})
    assert invalid.status_code == 403
    valid = client.post("/api/v1/registry/bootstrap")
    assert valid.status_code == 201


def test_security_response_headers_are_applied(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    api_response = client.get("/api/v1/status")
    assert api_response.headers["cache-control"] == "no-store"

def test_auth_cookies_have_expected_http_only_and_same_site_attributes(client):
    response = client.post(
        "/api/v1/auth/bootstrap",
        json={"email": "owner@example.com", "password": "a-very-long-test-password"},
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    assert response.status_code == 201
    set_cookie_headers = response.headers.get_list("set-cookie")
    session_cookie = next(value for value in set_cookie_headers if value.startswith("aihq_session="))
    csrf_cookie = next(value for value in set_cookie_headers if value.startswith("aihq_csrf="))
    assert "httponly" in session_cookie.lower()
    assert "samesite=lax" in session_cookie.lower()
    assert "httponly" not in csrf_cookie.lower()
    assert "samesite=lax" in csrf_cookie.lower()


def test_auth_responses_are_not_cacheable(client):
    payload = {"email": "owner@example.com", "password": "a-very-long-test-password"}
    bootstrap = client.post(
        "/api/v1/auth/bootstrap",
        json=payload,
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    assert bootstrap.headers["cache-control"] == "no-store"

    login = client.post("/api/v1/auth/login", json=payload)
    assert login.status_code == 200
    assert login.headers["cache-control"] == "no-store"

    owner = client.get("/api/v1/auth/me")
    assert owner.status_code == 200
    assert owner.headers["cache-control"] == "no-store"


def test_revoked_permission_grant_cannot_be_revoked_twice_and_can_be_reissued(client):
    client.post(
        "/api/v1/auth/bootstrap",
        json={"email": "owner@example.com", "password": "a-very-long-test-password"},
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    client.headers.update({"X-CSRF-Token": client.cookies["aihq_csrf"]})
    payload = {
        "actor_type": "agent", "actor_id": "COS-001",
        "action": "summarize", "resource": "document:reissue-test",
    }

    first = client.post("/api/v1/permissions/grants", json=payload)
    assert first.status_code == 201
    grant_id = first.json()["grant_id"]

    revoked = client.delete(f"/api/v1/permissions/grants/{grant_id}")
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"

    repeated_revoke = client.delete(f"/api/v1/permissions/grants/{grant_id}")
    assert repeated_revoke.status_code == 404

    reissued = client.post("/api/v1/permissions/grants", json=payload)
    assert reissued.status_code == 201
    assert reissued.json()["grant_id"] != grant_id

@pytest.mark.parametrize("expires_in_minutes", [0, 31])
def test_owner_approval_rejects_expiry_outside_allowed_range(client, expires_in_minutes):
    client.post(
        "/api/v1/auth/bootstrap",
        json={"email": "owner@example.com", "password": "a-very-long-test-password"},
        headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
    )
    client.headers.update({"X-CSRF-Token": client.cookies["aihq_csrf"]})

    response = client.post("/api/v1/permissions/approvals", json={
        "actor_type": "agent",
        "actor_id": "COS-001",
        "action": "publish",
        "resource": "post:expiry-boundary",
        "expires_in_minutes": expires_in_minutes,
    })

    assert response.status_code == 422
    assert client.get("/api/v1/permissions/approvals").json()["total"] == 0

def test_login_throttle_is_shared_across_email_case_variants(client):
    for email in (
        "UNKNOWN@example.com",
        "unknown@EXAMPLE.COM",
        "Unknown@Example.com",
        "uNkNoWn@example.com",
    ):
        response = client.post("/api/v1/auth/login", json={
            "email": email, "password": "incorrect-password"
        })
        assert response.status_code == 401

    blocked = client.post("/api/v1/auth/login", json={
        "email": "UNKNOWN@EXAMPLE.COM", "password": "incorrect-password"
    })
    assert blocked.status_code == 429
    assert blocked.headers.get("retry-after") == "900"

