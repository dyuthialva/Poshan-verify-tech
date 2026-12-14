"""Validation tests for Phase 2 SQLAlchemy models and synthetic dataset generation."""

from datetime import date, datetime, timezone

from sqlalchemy import inspect

from app.extensions import db
from app.integrations.synthetic_generator import (
    generate_synthetic_dataset,
    load_synthetic_data_to_db,
    save_synthetic_files,
)
from app.models import (
    AnganwadiCentre,
    Child,
    FollowUpCase,
    Measurement,
    Referral,
    SupervisoryVisit,
    VerificationRecord,
)


def test_all_seven_core_tables_are_created(app):
    with app.app_context():
        table_names = set(inspect(db.engine).get_table_names())

    expected = {
        "anganwadi_centres",
        "children",
        "measurements",
        "supervisory_visits",
        "verification_records",
        "follow_up_cases",
        "referrals",
    }
    assert expected.issubset(table_names)


def test_models_crud_and_relationships(app):
    with app.app_context():
        centre = AnganwadiCentre(
            centre_code="AWC-TEST-01",
            centre_name="Test Synthetic Centre",
            sector_name="Sector Test",
        )
        db.session.add(centre)
        db.session.flush()

        child = Child(
            child_code="SYN-TEST-001",
            centre_id=centre.id,
            full_name="Demo Child Test",
            sex="F",
            age_months_at_baseline=24,
            baseline_nutrition_status="MAM",
        )
        db.session.add(child)
        db.session.flush()

        measurement = Measurement(
            measurement_code="SYN-M-TEST-001",
            child_id=child.id,
            centre_id=centre.id,
            visit_month="2026-12",
            visit_index=6,
            scheduled_date=date(2026, 12, 15),
            measurement_date=date(2026, 12, 15),
            age_months=29,
            weight_kg=10.5,
            height_cm=86.0,
            is_missing=False,
        )
        db.session.add(measurement)
        db.session.flush()

        visit = SupervisoryVisit(
            visit_code="SV-TEST-001",
            centre_id=centre.id,
            visit_type="TARGETED",
            status="COMPLETED",
            supervisor_name="Demo Supervisor",
            scheduled_date=date(2026, 12, 18),
            completed_date=date(2026, 12, 18),
        )
        db.session.add(visit)
        db.session.flush()

        verification = VerificationRecord(
            measurement_id=measurement.id,
            visit_id=visit.id,
            centre_id=centre.id,
            child_id=child.id,
            original_weight_kg=measurement.weight_kg,
            original_height_cm=measurement.height_cm,
            verified_weight_kg=10.2,
            verified_height_cm=86.2,
            verification_status="CORRECTED",
            correction_reason="Independent remeasurement",
            verified_by="Demo Supervisor",
            verified_at=datetime.now(timezone.utc),
        )
        db.session.add(verification)

        case = FollowUpCase(
            case_code="CASE-TEST-001",
            child_id=child.id,
            centre_id=centre.id,
            trigger_source="GROWTH_DECLINE",
            priority_level="HIGH",
            status="REFERRED",
            assigned_role="ANM",
            assigned_to="Demo ANM",
            due_date=date(2026, 12, 25),
        )
        db.session.add(case)
        db.session.flush()

        referral = Referral(
            referral_code="REF-TEST-001",
            case_id=case.id,
            child_id=child.id,
            facility_type="PHC",
            facility_name="Demo Primary Health Centre",
            reason="Growth concern review",
            referred_date=date(2026, 12, 19),
        )
        db.session.add(referral)
        db.session.commit()

        assert centre.children[0].child_code == "SYN-TEST-001"
        assert measurement.weight_kg == 10.5  # Original measurement preserved
        assert measurement.verification_records[0].verified_weight_kg == 10.2
        assert case.referrals[0].facility_type == "PHC"


def test_synthetic_dataset_reproducibility_counts_and_label_isolation(tmp_path):
    ds1 = generate_synthetic_dataset(seed=42)
    ds2 = generate_synthetic_dataset(seed=42)

    assert len(ds1.centres_df) == 30
    assert len(ds1.children_df) == 1800
    assert len(ds1.measurements_df) == 10800
    assert ds1.centres_df.equals(ds2.centres_df)
    assert ds1.children_df.equals(ds2.children_df)
    assert ds1.measurements_df.equals(ds2.measurements_df)

    # Operational tables must never contain hidden error-injection label columns.
    forbidden_cols = {"injected_label", "is_error_injected", "centre_scenario", "child_scenario"}
    assert forbidden_cols.isdisjoint(set(ds1.measurements_df.columns))
    assert forbidden_cols.isdisjoint(set(ds1.children_df.columns))
    assert forbidden_cols.isdisjoint(set(ds1.centres_df.columns))

    # All synthetic flags must be explicit.
    assert ds1.centres_df["is_synthetic"].all()
    assert ds1.children_df["is_synthetic"].all()
    assert ds1.measurements_df["is_synthetic"].all()

    # Mixed-error demo centre AWC-021 must include multiple scenarios.
    awc_021_labels = set(
        ds1.evaluation_labels_df[ds1.evaluation_labels_df["centre_code"] == "AWC-021"]["injected_label"]
    )
    assert {
        "EXCESSIVE_ROUNDING",
        "REPEATED_WEIGHT",
        "SCALE_BIAS_PLUS_0_3",
        "UNUSUALLY_SIMILAR",
        "MISSING_MEASUREMENT",
        "DECLINING_GROWTH",
    }.issubset(awc_021_labels)

    # All required scenarios appear across the dataset.
    all_labels = set(ds1.evaluation_labels_df["injected_label"])
    assert "NORMAL" in all_labels
    assert "PREVIOUSLY_SAM" in all_labels or "PREVIOUSLY_MAM" in all_labels

    # Saving to isolated temp paths preserves separation cleanly.
    paths = save_synthetic_files(
        ds1,
        synthetic_dir=tmp_path / "synthetic",
        evaluation_dir=tmp_path / "evaluation",
    )
    assert paths["centres_csv"].exists()
    assert paths["measurements_csv"].exists()
    assert paths["evaluation_labels_csv"].exists()


def test_load_synthetic_subset_into_sqlite(app):
    small_ds = generate_synthetic_dataset(seed=42, num_centres=2, children_per_centre=5)
    with app.app_context():
        counts = load_synthetic_data_to_db(small_ds, reset=True)
        assert counts["centres"] == 2
        assert counts["children"] == 10
        assert counts["measurements"] == 60
        assert AnganwadiCentre.query.count() == 2
        assert Child.query.count() == 10
        assert Measurement.query.count() == 60
