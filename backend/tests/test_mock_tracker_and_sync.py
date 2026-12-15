"""Tests for simulated /mock-tracker/* API and /api/sync integration boundary."""

from pathlib import Path

from app import create_app
from app.integrations.synthetic_generator import generate_synthetic_dataset, save_synthetic_files
from app.integrations.tracker_client import BasePoshanTrackerClient
from app.services.sync_service import sync_from_tracker


def _create_isolated_app_with_mock_data(tmp_path: Path, num_centres: int = 2, children_per_centre: int = 5):
    synthetic_dir = tmp_path / "synthetic"
    evaluation_dir = tmp_path / "evaluation"
    dataset = generate_synthetic_dataset(
        seed=42,
        num_centres=num_centres,
        children_per_centre=children_per_centre,
    )
    save_synthetic_files(dataset, synthetic_dir=synthetic_dir, evaluation_dir=evaluation_dir)
    app = create_app(
        config_name="testing",
        config_overrides={"MOCK_TRACKER_DATA_DIR": str(synthetic_dir)},
    )
    return app, dataset


def test_mock_tracker_endpoints_return_synthetic_records_and_hide_eval_labels(tmp_path):
    app, _ = _create_isolated_app_with_mock_data(tmp_path)
    client = app.test_client()

    centres_resp = client.get("/mock-tracker/centres")
    assert centres_resp.status_code == 200
    centres_data = centres_resp.get_json()
    assert centres_data["is_synthetic"] is True
    assert centres_data["total"] == 2
    assert len(centres_data["records"]) == 2

    children_resp = client.get("/mock-tracker/children?centre_code=AWC-001&limit=3&offset=1")
    assert children_resp.status_code == 200
    children_data = children_resp.get_json()
    assert children_data["total"] == 5
    assert children_data["count"] == 3
    assert all(row["centre_code"] == "AWC-001" for row in children_data["records"])

    meas_resp = client.get("/mock-tracker/measurements?limit=5")
    assert meas_resp.status_code == 200
    meas_data = meas_resp.get_json()
    assert meas_data["total"] == 60
    assert meas_data["count"] == 5
    forbidden = {"injected_label", "is_error_injected", "centre_scenario", "child_scenario"}
    for row in meas_data["records"]:
        assert forbidden.isdisjoint(set(row.keys()))

    ref_resp = client.get("/mock-tracker/referrals")
    assert ref_resp.status_code == 200
    assert ref_resp.get_json()["resource"] == "referrals"


def test_mock_tracker_rejects_invalid_query_params_and_missing_dataset(tmp_path):
    app = create_app(
        config_name="testing",
        config_overrides={"MOCK_TRACKER_DATA_DIR": str(tmp_path / "missing_dir")},
    )
    client = app.test_client()

    bad_param = client.get("/mock-tracker/centres?limit=abc")
    assert bad_param.status_code == 400
    assert bad_param.get_json()["error"]["code"] == "invalid_query_param"

    missing_ds = client.get("/mock-tracker/centres")
    assert missing_ds.status_code == 503
    assert missing_ds.get_json()["error"]["code"] == "mock_tracker_dataset_missing"


def test_sync_imports_deduplicates_and_records_status(tmp_path):
    app, _ = _create_isolated_app_with_mock_data(tmp_path)
    client = app.test_client()

    # Before first sync
    status_before = client.get("/api/sync/status")
    assert status_before.status_code == 200
    before_data = status_before.get_json()
    assert before_data["status"] == "never_synced"
    assert before_data["last_successful_sync_at"] is None
    assert before_data["database_totals"]["centres"] == 0

    # Authenticate as prototype CDPO before triggering sync
    assert client.post("/api/auth/login", json={"role": "CDPO", "passcode": "demo-cdpo"}).status_code == 200

    # First sync imports all records
    sync_one = client.post("/api/sync")
    assert sync_one.status_code == 200
    one_data = sync_one.get_json()
    assert one_data["status"] == "success"
    assert one_data["imported"]["centres"] == 2
    assert one_data["imported"]["children"] == 10
    assert one_data["imported"]["measurements"] == 60
    assert one_data["skipped_duplicates"] == 0
    assert one_data["validation_errors_count"] == 0
    assert one_data["database_totals"]["centres"] == 2
    assert one_data["database_totals"]["children"] == 10
    assert one_data["database_totals"]["measurements"] == 60

    # Status after sync shows last successful timestamp
    status_after = client.get("/api/sync/status")
    assert status_after.status_code == 200
    after_data = status_after.get_json()
    assert after_data["status"] == "synced"
    assert isinstance(after_data["last_successful_sync_at"], str)
    assert after_data["database_totals"]["measurements"] == 60

    # Second sync prevents duplicates
    sync_two = client.post("/api/sync")
    assert sync_two.status_code == 200
    two_data = sync_two.get_json()
    assert two_data["imported"] == {
        "centres": 0,
        "children": 0,
        "measurements": 0,
        "referrals": 0,
    }
    assert two_data["skipped_duplicates"] >= 72
    assert two_data["database_totals"]["measurements"] == 60


class _CustomStubTrackerClient(BasePoshanTrackerClient):
    """Demonstrates swapping the tracker provider without changing sync business logic."""

    source_name = "STUB_AUTHORISED_API"

    def fetch_centres(self) -> list[dict]:
        return [
            {"centre_code": "AWC-STUB-1", "centre_name": "Stub Centre", "sector_name": "Sector S"},
            {"centre_code": "", "centre_name": "Missing Code", "sector_name": "Sector S"},
        ]

    def fetch_children(self) -> list[dict]:
        return [
            {
                "child_code": "SYN-STUB-1",
                "centre_code": "AWC-STUB-1",
                "full_name": "Stub Child",
                "sex": "F",
                "age_months_at_baseline": 18,
                "baseline_nutrition_status": "SAM",
                "has_urgent_clinical_alert": True,
            },
            {
                "child_code": "SYN-STUB-BAD",
                "centre_code": "AWC-STUB-1",
                "full_name": "Bad Sex Child",
                "sex": "X",
                "age_months_at_baseline": 18,
                "baseline_nutrition_status": "NORMAL",
            },
        ]

    def fetch_measurements(self) -> list[dict]:
        return [
            {
                "measurement_code": "SYN-M-STUB-1",
                "child_code": "SYN-STUB-1",
                "centre_code": "AWC-STUB-1",
                "visit_month": "2026-12",
                "visit_index": 1,
                "scheduled_date": "2026-12-15",
                "measurement_date": "2026-12-15",
                "age_months": 18,
                "weight_kg": 8.4,
                "height_cm": 76.5,
                "is_missing": False,
            },
            {
                "measurement_code": "SYN-M-STUB-BAD",
                "child_code": "SYN-STUB-1",
                "centre_code": "AWC-STUB-1",
                "visit_month": "2026-12",
                "visit_index": 2,
                "scheduled_date": "2026-12-15",
                "measurement_date": "2026-12-15",
                "age_months": 19,
                "weight_kg": -2.0,
                "height_cm": 76.5,
                "is_missing": False,
            },
        ]

    def fetch_referrals(self) -> list[dict]:
        return [
            {
                "referral_code": "SYN-REF-STUB-1",
                "child_code": "SYN-STUB-1",
                "facility_type": "NRC",
                "facility_name": "Demo NRC",
                "reason": "Urgent SAM follow-up",
                "referred_date": "2026-12-15",
            },
            {
                "referral_code": "SYN-REF-BAD",
                "child_code": "SYN-STUB-1",
                "facility_type": "INVALID_FAC",
                "facility_name": "Unknown",
                "reason": "Bad type",
                "referred_date": "2026-12-15",
            },
        ]


def test_sync_validates_fields_and_supports_swappable_provider(app):
    with app.app_context():
        result = sync_from_tracker(tracker_client=_CustomStubTrackerClient())

    assert result["source_name"] == "STUB_AUTHORISED_API"
    assert result["imported"] == {
        "centres": 1,
        "children": 1,
        "measurements": 1,
        "referrals": 1,
    }
    assert result["validation_errors_count"] == 4
    assert result["database_totals"]["follow_up_cases"] == 1
    assert result["database_totals"]["referrals"] == 1
