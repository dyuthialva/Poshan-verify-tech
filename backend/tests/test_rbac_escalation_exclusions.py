"""Tests for Phase 6 (RBAC), Phase 7 (Escalation), Phase 8 (Exclusions), and Phase 9 (Sync History)."""

from datetime import date

from app import create_app
from app.extensions import db
from app.integrations.synthetic_generator import generate_synthetic_dataset, load_synthetic_data_to_db
from app.models.workflow import CaseEvent


def _seeded_client(grace_days: int = 0):
    app = create_app(
        "testing",
        {
            "DEMO_DATE": "2026-12-31",
            "ESCALATION_GRACE_DAYS": grace_days,
            "ESCALATION_TARGET_ROLE": "CDPO",
        },
    )
    with app.app_context():
        load_synthetic_data_to_db(generate_synthetic_dataset(seed=42, num_centres=30, children_per_centre=60))
    return app, app.test_client()


def test_rbac_enforcement_across_all_four_prototype_roles():
    app, client = _seeded_client()

    # Unauthenticated mutation must fail with 401
    assert client.post("/api/visits").status_code == 401
    assert client.post("/api/sync").status_code == 401

    # Invalid passcode rejected
    bad_login = client.post("/api/auth/login", json={"role": "CDPO", "passcode": "wrong"})
    assert bad_login.status_code == 401

    # AWW cannot generate visits, create cases, or sync, but can list priorities and create an exclusion
    assert client.post("/api/auth/login", json={"role": "AWW", "passcode": "demo-aww"}).status_code == 200
    assert client.post("/api/visits").status_code == 403
    assert client.post("/api/sync").status_code == 403
    concerns = client.get("/api/priorities").get_json()["concerns"]
    missed_child = next(c for c in concerns if "Missing" in c["reasons"])
    assert client.post("/api/cases", json={"child_id": missed_child["id"]}).status_code == 403
    ex_resp = client.post(
        "/api/exclusions",
        json={
            "child_id": missed_child["id"],
            "kind": "temporary_absence",
            "start": "2026-12-01",
            "notes": "Family visiting relatives",
        },
    )
    assert ex_resp.status_code == 201

    # HEALTHCARE can create & close cases, but cannot generate supervisory visits or revoke exclusions
    assert client.post("/api/auth/login", json={"role": "HEALTHCARE", "passcode": "demo-hc"}).status_code == 200
    assert client.post("/api/visits").status_code == 403
    urgent_child = next(c for c in concerns if "Urgent" in c["reasons"])
    case_resp = client.post("/api/cases", json={"child_id": urgent_child["id"]})
    assert case_resp.status_code == 201
    cid = case_resp.get_json()["id"]
    # Healthcare cannot Assign (Supervisor/CDPO permission)
    assert client.patch(f"/api/cases/{cid}", json={"action": "Assign", "role": "ANM", "due": "2026-12-30"}).status_code == 403
    # Healthcare can record Assessment + Follow-up plan and Close
    assert (
        client.patch(
            f"/api/cases/{cid}",
            json={"action": "Assessment", "note": "Clinical checkup done", "follow_up_plan": "Reweigh in 14 days"},
        ).status_code
        == 200
    )
    close_resp = client.patch(
        f"/api/cases/{cid}",
        json={"action": "Close", "note": "Caregiver counselled", "follow_up_plan": "Biweekly AWC weighings"},
    )
    assert close_resp.status_code == 200
    assert close_resp.get_json()["follow_up_plan"] == "Biweekly AWC weighings"

    # SUPERVISOR can generate visits and assign/escalate, but cannot sync
    assert client.post("/api/auth/login", json={"role": "SUPERVISOR", "passcode": "demo-sup"}).status_code == 200
    assert client.post("/api/sync").status_code == 403
    assert client.post("/api/visits").status_code == 201

    # Logout clears role
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").get_json()["authenticated"] is False


def test_automated_and_manual_escalation_prevents_duplicates():
    app, client = _seeded_client(grace_days=0)
    assert client.post("/api/auth/login", json={"role": "CDPO", "passcode": "demo-cdpo"}).status_code == 200

    concerns = client.get("/api/priorities").get_json()["concerns"]
    growth_child = next(c for c in concerns if c["rank"] == 3)
    cid = client.post("/api/cases", json={"child_id": growth_child["id"]}).get_json()["id"]
    # Assign an overdue deadline (< 2026-12-31)
    assert client.patch(f"/api/cases/{cid}", json={"action": "Assign", "role": "ANM", "due": "2026-12-28"}).status_code == 200

    # First automated escalation sweep escalates once
    esc1 = client.post("/api/cases/escalate")
    assert esc1.status_code == 200
    assert esc1.get_json()["escalated_count"] == 1

    # Second sweep must NOT emit a duplicate escalation event
    esc2 = client.post("/api/cases/escalate")
    assert esc2.status_code == 200
    assert esc2.get_json()["escalated_count"] == 0

    # Manual duplicate escalation must return 400
    dup = client.patch(f"/api/cases/{cid}", json={"action": "Escalate", "note": "Retry"})
    assert dup.status_code == 400

    with app.app_context():
        events = CaseEvent.query.filter_by(case_id=cid, action="Escalated").all()
        assert len(events) == 1


def test_exclusion_reasons_transparent_monitoring_and_revocation():
    app, client = _seeded_client()
    assert client.post("/api/auth/login", json={"role": "SUPERVISOR", "passcode": "demo-sup"}).status_code == 200

    before = client.get("/api/priorities").get_json()
    missed = [c for c in before["concerns"] if "Missing" in c["reasons"]]
    target = missed[0]

    created = client.post(
        "/api/exclusions",
        json={
            "child_id": target["id"],
            "kind": "migration",
            "start": "2026-12-01",
            "notes": "Seasonal family migration documented by AWW",
        },
    )
    assert created.status_code == 201
    ex_id = created.get_json()["id"]

    during = client.get("/api/priorities").get_json()
    assert during["excluded_count"] == 1
    assert during["excluded_children"][0]["code"] == target["code"]
    assert all(c["id"] != target["id"] for c in during["concerns"] if "Missing" in c["reasons"])

    # Revoking preserves record in /api/exclusions with revoked_at timestamp and restores monitoring
    revoked = client.patch(f"/api/exclusions/{ex_id}/revoke")
    assert revoked.status_code == 200
    assert revoked.get_json()["revoked_at"] is not None

    all_excl = client.get("/api/exclusions").get_json()["exclusions"]
    assert len(all_excl) == 1 and all_excl[0]["revoked_at"] is not None
    after = client.get("/api/priorities").get_json()
    assert after["excluded_count"] == 0
    assert any(c["id"] == target["id"] and "Missing" in c["reasons"] for c in after["concerns"])


def test_workflow_services_safe_outside_http_request_context():
    from app.services.workflow import generate, screening, update

    app, _ = _seeded_client()
    with app.app_context():
        result = generate(42)
        assert result["created"] == 2
        concern = screening()["concerns"][0]
        created = update({"child_id": concern["id"]})
        assert created["status"] == "Open"
