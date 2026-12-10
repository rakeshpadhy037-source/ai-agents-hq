"""End-to-end tests for authenticated agent task ownership and lifecycle."""
import pytest
from fastapi.testclient import TestClient


from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = factory()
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
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def provision_agent(client, agent_id="COS-001", initialize=True):
    if initialize:
        owner = client.post(
            "/api/v1/auth/bootstrap",
            json={"email": "owner@example.com", "password": "a-very-long-test-password"},
            headers={"X-Bootstrap-Secret": "test-only-bootstrap-secret"},
        )
        assert owner.status_code == 201
        client.headers.update({"X-CSRF-Token": client.cookies["aihq_csrf"]})
        catalogue = client.post("/api/v1/registry/bootstrap")
        assert catalogue.status_code == 201
    response = client.post(f"/api/v1/registry/{agent_id}/credentials", json={"ttl_days": 2})
    assert response.status_code == 201
    return response.json()["credential"]


def test_agent_identity_is_derived_from_bearer_not_client_claims(client):
    token = provision_agent(client)
    response = client.get(
        "/api/v1/agent-runtime/identity",
        headers={"Authorization": f"Bearer {token}", "X-Agent-Id": "AGT-FAKE"},
    )
    assert response.status_code == 200
    assert response.json()["agent_id"] == "COS-001"
    assert response.json()["agent_type"] == "chief_of_staff"
    assert response.json()["name"] == "Chief of Staff"
    assert response.json()["role"] == "Operations Coordinator"
    assert response.json()["reports_to"] == "CMD-001"
    assert "department managers" in response.json()["responsibilities"]


def test_owner_assigns_task_agent_claims_and_completes_only_its_task(client):
    token = provision_agent(client)
    created = client.post("/api/v1/tasks", json={
        "agent_id": "COS-001", "title": "Prepare daily brief",
        "input_text": "Summarize the current project milestones.",
    })
    assert created.status_code == 201
    task_id = created.json()["task_id"]
    headers = {"Authorization": f"Bearer {token}"}

    claimed = client.post("/api/v1/agent-runtime/tasks/claim", headers=headers)
    assert claimed.status_code == 200
    assert claimed.json()["task"]["task_id"] == task_id
    assert claimed.json()["task"]["status"] == "claimed"

    completed = client.post(
        f"/api/v1/agent-runtime/tasks/{task_id}/complete",
        json={"result_text": "Milestones summarized."}, headers=headers,
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    tasks = client.get("/api/v1/tasks").json()["tasks"]
    assert tasks[0]["status"] == "completed"
    assert tasks[0]["result_text"] == "Milestones summarized."


def test_agent_endpoints_reject_missing_invalid_and_replayed_claims(client):
    assert client.get("/api/v1/agent-runtime/identity").status_code == 401
    token = provision_agent(client)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/agent-runtime/identity", headers={
        "Authorization": "Bearer invalid-token"
    }).status_code == 401
    empty = client.post("/api/v1/agent-runtime/tasks/claim", headers=headers)
    assert empty.status_code == 200
    assert empty.json()["task"] is None


def test_owner_can_cancel_pending_task_and_agent_cannot_claim_it(client):
    token = provision_agent(client)
    created = client.post("/api/v1/tasks", json={
        "agent_id": "COS-001", "title": "Cancelled task", "input_text": "Do not run this."
    })
    assert created.status_code == 201
    task_id = created.json()["task_id"]
    cancelled = client.post(f"/api/v1/tasks/{task_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    claim = client.post(
        "/api/v1/agent-runtime/tasks/claim",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert claim.status_code == 200
    assert claim.json()["task"] is None


def test_commander_delegates_to_direct_report_and_waits_for_child_result(client):
    commander_token = provision_agent(client, "CMD-001")
    chief_token = provision_agent(client, "COS-001", initialize=False)
    created = client.post("/api/v1/tasks", json={
        "agent_id": "CMD-001", "title": "Coordinate platform review",
        "input_text": "Coordinate a review and return a consolidated result.",
    })
    assert created.status_code == 201
    parent_id = created.json()["task_id"]
    commander_headers = {"Authorization": f"Bearer {commander_token}"}
    chief_headers = {"Authorization": f"Bearer {chief_token}"}

    assert client.post("/api/v1/agent-runtime/tasks/claim", headers=commander_headers).json()["task"]["task_id"] == parent_id

    forbidden = client.post(
        f"/api/v1/agent-runtime/tasks/{parent_id}/delegate",
        json={"agent_id": "MGR-001", "title": "Skip hierarchy", "input_text": "Not allowed"},
        headers=commander_headers,
    )
    assert forbidden.status_code == 403

    delegated = client.post(
        f"/api/v1/agent-runtime/tasks/{parent_id}/delegate",
        json={"agent_id": "COS-001", "title": "Coordinate managers", "input_text": "Coordinate approved work."},
        headers=commander_headers,
    )
    assert delegated.status_code == 201
    child_id = delegated.json()["task_id"]

    blocked_parent = client.post(
        f"/api/v1/agent-runtime/tasks/{parent_id}/complete",
        json={"result_text": "Premature"}, headers=commander_headers,
    )
    assert blocked_parent.status_code == 409

    claimed_child = client.post("/api/v1/agent-runtime/tasks/claim", headers=chief_headers)
    assert claimed_child.json()["task"]["task_id"] == child_id
    child_done = client.post(
        f"/api/v1/agent-runtime/tasks/{child_id}/complete",
        json={"result_text": "Manager coordination complete."}, headers=chief_headers,
    )
    assert child_done.status_code == 200

    parent_done = client.post(
        f"/api/v1/agent-runtime/tasks/{parent_id}/complete",
        json={"result_text": "Platform review coordinated."}, headers=commander_headers,
    )
    assert parent_done.status_code == 200


def test_owner_monitoring_and_audit_endpoints_are_protected_and_count_events(client):
    assert client.get("/api/v1/monitoring/summary").status_code == 401
    provision_agent(client)
    created = client.post("/api/v1/tasks", json={
        "agent_id": "COS-001", "title": "Monitoring test", "input_text": "Test task."
    })
    assert created.status_code == 201
    summary = client.get("/api/v1/monitoring/summary")
    assert summary.status_code == 200
    assert summary.json()["agent_status"]["configured"] == 1
    assert summary.json()["task_status"]["pending"] == 1
    events = client.get("/api/v1/audit-events?limit=20")
    assert events.status_code == 200
    assert events.json()["total"] > 0


def test_owner_cancelling_parent_also_cancels_delegated_children(client):
    commander_token = provision_agent(client, "CMD-001")
    chief_token = provision_agent(client, "COS-001", initialize=False)
    created = client.post("/api/v1/tasks", json={
        "agent_id": "CMD-001", "title": "Parent to stop", "input_text": "Delegate this."
    })
    parent_id = created.json()["task_id"]
    commander_headers = {"Authorization": f"Bearer {commander_token}"}
    chief_headers = {"Authorization": f"Bearer {chief_token}"}
    client.post("/api/v1/agent-runtime/tasks/claim", headers=commander_headers)
    delegated = client.post(
        f"/api/v1/agent-runtime/tasks/{parent_id}/delegate",
        json={"agent_id": "COS-001", "title": "Child to stop", "input_text": "This must not run."},
        headers=commander_headers,
    )
    assert delegated.status_code == 201
    cancelled = client.post(f"/api/v1/tasks/{parent_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["cancelled_descendants"] == 1
    child_claim = client.post("/api/v1/agent-runtime/tasks/claim", headers=chief_headers)
    assert child_claim.json()["task"] is None


def test_agent_task_lease_heartbeat_and_expiry_recovery(client, monkeypatch):
    from datetime import datetime as RealDateTime, timedelta
    import app.agent_runtime as runtime

    token = provision_agent(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post("/api/v1/tasks", json={
        "agent_id": "COS-001", "title": "Recoverable task", "input_text": "Run safely."
    })
    task_id = created.json()["task_id"]
    claimed = client.post("/api/v1/agent-runtime/tasks/claim", headers=headers)
    assert claimed.status_code == 200
    assert claimed.json()["task"]["attempt_count"] == 1
    assert client.post(f"/api/v1/agent-runtime/tasks/{task_id}/heartbeat", headers=headers).status_code == 200

    class FutureDateTime:
        @staticmethod
        def utcnow():
            return RealDateTime.utcnow() + timedelta(minutes=6)

    monkeypatch.setattr(runtime, "datetime", FutureDateTime)
    stale_completion = client.post(
        f"/api/v1/agent-runtime/tasks/{task_id}/complete",
        json={"result_text": "Late result must be rejected."}, headers=headers,
    )
    assert stale_completion.status_code == 409
    recovered = client.post("/api/v1/agent-runtime/tasks/claim", headers=headers)
    assert recovered.status_code == 200
    assert recovered.json()["task"]["task_id"] == task_id
    assert recovered.json()["task"]["attempt_count"] == 2


def test_task_lease_attempt_limit_marks_task_failed(client, monkeypatch):
    from datetime import datetime as RealDateTime, timedelta
    import app.agent_runtime as runtime

    token = provision_agent(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post("/api/v1/tasks", json={
        "agent_id": "COS-001", "title": "Exhaust retries", "input_text": "Run safely."
    })
    task_id = created.json()["task_id"]
    for attempt in range(4):
        class FutureDateTime:
            @staticmethod
            def utcnow():
                return RealDateTime.utcnow() + timedelta(minutes=6 * (attempt + 1))
        monkeypatch.setattr(runtime, "datetime", FutureDateTime)
        claim = client.post("/api/v1/agent-runtime/tasks/claim", headers=headers)
        if attempt < 3:
            assert claim.json()["task"]["task_id"] == task_id
        else:
            assert claim.json()["task"] is None
    task = next(row for row in client.get("/api/v1/tasks").json()["tasks"] if row["task_id"] == task_id)
    assert task["status"] == "failed"
    assert task["attempt_count"] == 3



def test_owner_can_queue_a_bounded_commander_plan(client):
    commander_token = provision_agent(client, "CMD-001")
    provision_agent(client, "COS-001", initialize=False)
    response = client.post("/api/v1/commander/plan", json={
        "goal": "Build and test a secure mobile app authentication flow."
    })
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued_for_commander"
    assert body["execution_started"] is False
    assert body["plan"]["planning_mode"] == "deterministic_draft"
    assert body["plan"]["autonomous_reasoning"] is False
    assert body["plan"]["suggested_department"] == "Security & Risk"
    assert body["plan"]["steps"][1]["owner"] == "COS-001"
    tasks = client.get("/api/v1/tasks").json()["tasks"]
    queued = next(task for task in tasks if task["task_id"] == body["task_id"])
    assert queued["agent_id"] == "CMD-001"
    assert queued["status"] == "pending"
    assert queued["title"].startswith("Plan:")
    assert commander_token.startswith("aihq_agent_")


def test_commander_plan_requires_configured_commander(client):
    provision_agent(client, "COS-001")
    response = client.post("/api/v1/commander/plan", json={
        "goal": "Prepare a bounded project review."
    })
    assert response.status_code == 409
    assert "Configure the AI Commander" in response.json()["detail"]



def test_owner_can_track_commander_plan_lifecycle(client):
    commander_token = provision_agent(client, "CMD-001")
    response = client.post("/api/v1/commander/plan", json={
        "goal": "Prepare a bounded product research review."
    })
    assert response.status_code == 201
    task_id = response.json()["task_id"]
    detail = client.get(f"/api/v1/commander/plans/{task_id}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "pending"
    assert detail.json()["plan"]["goal"] == "Prepare a bounded product research review."
    assert detail.json()["result_text"] is None

    claimed = client.post("/api/v1/agent-runtime/tasks/claim", headers={
        "Authorization": f"Bearer {commander_token}"
    })
    assert claimed.json()["task"]["task_id"] == task_id
    completed = client.post(
        f"/api/v1/agent-runtime/tasks/{task_id}/complete",
        json={"result_text": "Plan reviewed; no external actions performed."},
        headers={"Authorization": f"Bearer {commander_token}"},
    )
    assert completed.status_code == 200
    finished = client.get(f"/api/v1/commander/plans/{task_id}")
    assert finished.status_code == 200
    assert finished.json()["status"] == "completed"
    assert finished.json()["result_text"] == "Plan reviewed; no external actions performed."


def test_commander_plan_detail_hides_unknown_or_non_commander_tasks(client):
    provision_agent(client, "CMD-001")
    ordinary = client.post("/api/v1/tasks", json={
        "agent_id": "CMD-001", "title": "Not a plan", "input_text": "Ordinary task."
    })
    assert client.get(f"/api/v1/commander/plans/{ordinary.json()['task_id']}").status_code == 404
    assert client.get("/api/v1/commander/plans/not-a-real-id").status_code == 404



def test_commander_routing_uses_word_boundaries_and_rejects_blank_goal(client):
    provision_agent(client, "CMD-001")
    response = client.post("/api/v1/commander/plan", json={
        "goal": "I am happy with the current process and need a review."
    })
    assert response.status_code == 201
    assert response.json()["plan"]["suggested_department"] is None
    blank = client.post("/api/v1/commander/plan", json={"goal": "          "})
    assert blank.status_code == 422



def test_commander_workflow_tree_consolidates_nested_results(client):
    commander_token = provision_agent(client, "CMD-001")
    chief_token = provision_agent(client, "COS-001", initialize=False)
    manager_token = provision_agent(client, "MGR-001", initialize=False)

    planned = client.post("/api/v1/commander/plan", json={
        "goal": "Build a secure mobile authentication experience."
    })
    assert planned.status_code == 201
    root_id = planned.json()["task_id"]
    commander_headers = {"Authorization": f"Bearer {commander_token}"}
    chief_headers = {"Authorization": f"Bearer {chief_token}"}
    manager_headers = {"Authorization": f"Bearer {manager_token}"}

    root_claim = client.post("/api/v1/agent-runtime/tasks/claim", headers=commander_headers)
    assert root_claim.json()["task"]["task_id"] == root_id
    chief_child = client.post(
        f"/api/v1/agent-runtime/tasks/{root_id}/delegate",
        json={"agent_id": "COS-001", "title": "Coordinate security review",
              "input_text": "Coordinate a bounded security review."},
        headers=commander_headers,
    )
    assert chief_child.status_code == 201
    chief_id = chief_child.json()["task_id"]

    chief_claim = client.post("/api/v1/agent-runtime/tasks/claim", headers=chief_headers)
    assert chief_claim.json()["task"]["task_id"] == chief_id
    manager_child = client.post(
        f"/api/v1/agent-runtime/tasks/{chief_id}/delegate",
        json={"agent_id": "MGR-001", "title": "Review authentication controls",
              "input_text": "Review the authentication controls and report evidence."},
        headers=chief_headers,
    )
    assert manager_child.status_code == 201
    manager_id = manager_child.json()["task_id"]

    manager_claim = client.post("/api/v1/agent-runtime/tasks/claim", headers=manager_headers)
    assert manager_claim.json()["task"]["task_id"] == manager_id
    assert client.post(
        f"/api/v1/agent-runtime/tasks/{manager_id}/complete",
        json={"result_text": "Security review found the required controls present."},
        headers=manager_headers,
    ).status_code == 200
    assert client.post(
        f"/api/v1/agent-runtime/tasks/{chief_id}/complete",
        json={"result_text": "Coordinated review and checked specialist evidence."},
        headers=chief_headers,
    ).status_code == 200
    assert client.post(
        f"/api/v1/agent-runtime/tasks/{root_id}/complete",
        json={"result_text": "Consolidated the completed security review."},
        headers=commander_headers,
    ).status_code == 200

    workflow = client.get(f"/api/v1/commander/plans/{root_id}/workflow")
    assert workflow.status_code == 200
    body = workflow.json()
    assert body["workflow_status"] == "completed"
    assert body["tree"]["children"][0]["task_id"] == chief_id
    assert body["tree"]["children"][0]["children"][0]["task_id"] == manager_id
    rollup = body["consolidated_results"]
    assert rollup["is_final"] is True
    assert rollup["counts"] == {
        "completed": 3, "failed": 0, "open": 0, "nodes_included": 3
    }
    assert {item["agent_id"] for item in rollup["completed_outputs"]} == {
        "CMD-001", "COS-001", "MGR-001"
    }


def test_commander_workflow_endpoint_hides_non_plan_tasks(client):
    provision_agent(client, "CMD-001")
    ordinary = client.post("/api/v1/tasks", json={
        "agent_id": "CMD-001", "title": "Ordinary task", "input_text": "Not a plan."
    })
    assert ordinary.status_code == 201
    assert client.get(
        f"/api/v1/commander/plans/{ordinary.json()['task_id']}/workflow"
    ).status_code == 404
    assert client.get("/api/v1/commander/plans/not-a-real-id/workflow").status_code == 404



def test_commander_workflow_rollup_flags_failed_child_for_owner(client):
    commander_token = provision_agent(client, "CMD-001")
    chief_token = provision_agent(client, "COS-001", initialize=False)
    planned = client.post("/api/v1/commander/plan", json={
        "goal": "Coordinate a bounded operations review."
    })
    root_id = planned.json()["task_id"]
    commander_headers = {"Authorization": f"Bearer {commander_token}"}
    chief_headers = {"Authorization": f"Bearer {chief_token}"}
    assert client.post("/api/v1/agent-runtime/tasks/claim", headers=commander_headers).json()["task"]["task_id"] == root_id
    delegated = client.post(
        f"/api/v1/agent-runtime/tasks/{root_id}/delegate",
        json={"agent_id": "COS-001", "title": "Review operations",
              "input_text": "Review and report any blockers."},
        headers=commander_headers,
    )
    assert delegated.status_code == 201
    child_id = delegated.json()["task_id"]
    assert client.post("/api/v1/agent-runtime/tasks/claim", headers=chief_headers).json()["task"]["task_id"] == child_id
    failed = client.post(
        f"/api/v1/agent-runtime/tasks/{child_id}/fail",
        json={"reason": "Required evidence is unavailable."},
        headers=chief_headers,
    )
    assert failed.status_code == 200

    workflow = client.get(f"/api/v1/commander/plans/{root_id}/workflow")
    assert workflow.status_code == 200
    body = workflow.json()
    assert body["workflow_status"] == "needs_attention"
    assert body["consolidated_results"]["is_final"] is False
    assert body["consolidated_results"]["counts"]["failed"] == 1
    assert body["consolidated_results"]["failed_tasks"][0]["task_id"] == child_id
    assert body["consolidated_results"]["counts"]["open"] == 1



def test_chief_of_staff_can_inspect_only_its_leased_direct_child_tasks(client):
    commander_token = provision_agent(client, "CMD-001")
    chief_token = provision_agent(client, "COS-001", initialize=False)
    manager_token = provision_agent(client, "MGR-001", initialize=False)
    root = client.post("/api/v1/tasks", json={
        "agent_id": "CMD-001", "title": "Root coordination",
        "input_text": "Coordinate a bounded project review.",
    }).json()["task_id"]
    commander_headers = {"Authorization": f"Bearer {commander_token}"}
    chief_headers = {"Authorization": f"Bearer {chief_token}"}
    manager_headers = {"Authorization": f"Bearer {manager_token}"}
    assert client.post("/api/v1/agent-runtime/tasks/claim", headers=commander_headers).json()["task"]["task_id"] == root
    child = client.post(
        f"/api/v1/agent-runtime/tasks/{root}/delegate",
        json={"agent_id": "COS-001", "title": "Coordinate departments",
              "input_text": "Coordinate the assigned department managers."},
        headers=commander_headers,
    )
    chief_task_id = child.json()["task_id"]
    assert client.post("/api/v1/agent-runtime/tasks/claim", headers=chief_headers).json()["task"]["task_id"] == chief_task_id
    delegated = client.post(
        f"/api/v1/agent-runtime/tasks/{chief_task_id}/delegate",
        json={"agent_id": "MGR-001", "title": "Review department work",
              "input_text": "Review and return evidence."},
        headers=chief_headers,
    )
    assert delegated.status_code == 201
    view = client.get(
        f"/api/v1/agent-runtime/coordination/{chief_task_id}", headers=chief_headers
    )
    assert view.status_code == 200
    assert view.json()["counts"]["total"] == 1
    assert view.json()["direct_reports"][0]["agent_id"] == "MGR-001"
    assert client.get(
        f"/api/v1/agent-runtime/coordination/{chief_task_id}", headers=manager_headers
    ).status_code == 403
    assert client.get(
        f"/api/v1/agent-runtime/coordination/{root}", headers=chief_headers
    ).status_code == 404


def test_knowledge_manager_reads_only_active_non_confidential_records(client):
    kmm_token = provision_agent(client, "KMM-001")
    cos_token = provision_agent(client, "COS-001", initialize=False)
    public_record = client.post("/api/v1/knowledge", json={
        "title": "Public operating rule", "content": "Use owner approval.",
        "category": "governance", "sensitivity": "public",
    })
    internal_record = client.post("/api/v1/knowledge", json={
        "title": "Internal workflow", "content": "Review task evidence.",
        "category": "operations", "sensitivity": "internal",
    })
    confidential_record = client.post("/api/v1/knowledge", json={
        "title": "Confidential note", "content": "Do not expose this.",
        "category": "private", "sensitivity": "confidential",
    })
    assert all(item.status_code == 201 for item in [public_record, internal_record, confidential_record])
    archived_id = internal_record.json()["id"]
    assert client.delete(f"/api/v1/knowledge/{archived_id}").status_code == 200

    headers = {"Authorization": f"Bearer {kmm_token}"}
    response = client.get("/api/v1/agent-runtime/knowledge", headers=headers)
    assert response.status_code == 200
    assert response.json()["access"] == "read_only_non_confidential"
    assert [item["title"] for item in response.json()["records"]] == ["Public operating rule"]
    assert client.get(
        "/api/v1/agent-runtime/knowledge", headers={"Authorization": f"Bearer {cos_token}"}
    ).status_code == 403


def test_knowledge_manager_read_route_rejects_missing_agent_authentication(client):
    assert client.get("/api/v1/agent-runtime/knowledge").status_code == 401



def test_knowledge_manager_lexical_search_is_bounded_and_filters_nonconfidential_records(client):
    token = provision_agent(client, "KMM-001")
    headers = {"Authorization": f"Bearer {token}"}
    for title, content, sensitivity in [
        ("Mobile security checklist", "Require owner approval for sensitive actions.", "public"),
        ("Mobile release notes", "The app uses signed release builds.", "internal"),
        ("Mobile confidential plan", "Private security incident detail.", "confidential"),
    ]:
        response = client.post("/api/v1/knowledge", json={
            "title": title, "content": content, "category": "engineering",
            "sensitivity": sensitivity,
        })
        assert response.status_code == 201

    searched = client.get(
        "/api/v1/agent-runtime/knowledge?q=mobile&category=engineering&limit=1",
        headers=headers,
    )
    assert searched.status_code == 200
    assert searched.json()["search_mode"] == "lexical"
    assert searched.json()["total"] == 1
    assert "confidential" not in searched.json()["records"][0]["title"].lower()

    no_match = client.get(
        "/api/v1/agent-runtime/knowledge?q=nonexistentphrase",
        headers=headers,
    )
    assert no_match.status_code == 200
    assert no_match.json()["total"] == 0

    too_many = client.get("/api/v1/agent-runtime/knowledge?limit=101", headers=headers)
    assert too_many.status_code == 422
    too_short = client.get("/api/v1/agent-runtime/knowledge?q=x", headers=headers)
    assert too_short.status_code == 422



def test_knowledge_manager_search_treats_sql_wildcards_as_literal_text(client):
    token = provision_agent(client, "KMM-001")
    for title in ["Policy with 100% target", "General operating policy"]:
        created = client.post("/api/v1/knowledge", json={
            "title": title, "content": "Internal note.",
            "category": "operations", "sensitivity": "public",
        })
        assert created.status_code == 201
    response = client.get(
        "/api/v1/agent-runtime/knowledge?q=100%25",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["records"][0]["title"] == "Policy with 100% target"
