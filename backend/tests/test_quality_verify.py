"""Tests for Phase 4 Layer 1 statistical verification engine and /api/quality endpoints."""

from datetime import date
from pathlib import Path

import pandas as pd

from app import create_app
from app.analytics.quality_engine import (
    PRIORITY_HIGH,
    PRIORITY_INSUFFICIENT,
    PRIORITY_REVIEW,
    PRIORITY_ROUTINE,
    QualityThresholds,
    evaluate_all_centres,
)
from app.extensions import db
from app.integrations.synthetic_generator import generate_synthetic_dataset, load_synthetic_data_to_db
from app.models import AnganwadiCentre, Child, Measurement


def _make_centres_df(codes: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": idx + 1,
                "centre_code": code,
                "centre_name": f"Demo {code}",
                "sector_name": "Sector Test",
                "is_synthetic": True,
                "data_source": "SYNTHETIC_POSHAN_DEMO",
            }
            for idx, code in enumerate(codes)
        ]
    )


def test_insufficient_data_and_zero_mad_handled_safely():
    centres_df = _make_centres_df(["AWC-SMALL", "AWC-ZERO-1", "AWC-ZERO-2"])
    rows = []
    # AWC-SMALL has only 4 records (< 10 minimum).
    for i in range(4):
        rows.append(
            {
                "id": i + 1,
                "centre_id": 1,
                "child_id": 100 + i,
                "visit_index": 1,
                "age_months": 24,
                "weight_kg": 11.23,
                "height_cm": 85.0,
                "is_missing": False,
            }
        )
    # Two centres with identical metrics produce MAD == 0 safely without NaN.
    for cid in (2, 3):
        for i in range(12):
            rows.append(
                {
                    "id": cid * 100 + i,
                    "centre_id": cid,
                    "child_id": cid * 100 + i,
                    "visit_index": 1,
                    "age_months": 12 + (i % 36),
                    "weight_kg": round(8.11 + (i * 0.63), 2),
                    "height_cm": 75.0 + i,
                    "is_missing": False,
                }
            )

    result = evaluate_all_centres(centres_df, pd.DataFrame(rows))
    by_code = {c["centre_code"]: c for c in result["centres"]}

    assert by_code["AWC-SMALL"]["priority"] == PRIORITY_INSUFFICIENT
    assert by_code["AWC-ZERO-1"]["priority"] == PRIORITY_ROUTINE
    assert by_code["AWC-ZERO-2"]["priority"] == PRIORITY_ROUTINE
    assert result["summary"]["peer_benchmarks"]["rounding_pct"]["mad"] == 0.0


def test_avoid_double_counting_rounding_induced_repetition():
    centres_df = _make_centres_df(["AWC-RND"])
    rows = []
    # 10 children x 3 visits = 30 records all rounded to 10.0 kg -> triggers both rounding and repetition,
    # but repetition is purely at rounded .0 values so it must not double-count into High priority.
    seq = 1
    for ch in range(1, 11):
        for v in range(1, 4):
            rows.append(
                {
                    "id": seq,
                    "centre_id": 1,
                    "child_id": ch,
                    "visit_index": v,
                    "age_months": 10 + ch * 3 + v,
                    "weight_kg": 10.0 if ch % 2 == 0 else 12.5,
                    "height_cm": 80.0 + ch,
                    "is_missing": False,
                }
            )
            seq += 1

    # Lower min_weight_std_kg slightly here to isolate rounding + repetition interaction.
    cfg = QualityThresholds(min_weight_std_kg=1.0)
    result = evaluate_all_centres(centres_df, pd.DataFrame(rows), thresholds=cfg)
    profile = result["centres"][0]

    assert profile["metrics"]["rounding_pct"] == 100.0
    assert profile["metrics"]["repeated_pct"] == 100.0
    assert profile["independent_warning_count"] == 1
    assert profile["priority"] == PRIORITY_REVIEW
    assert any("end in .0 or .5 kg" in r for r in profile["reasons"])
    assert any("comparable weights are unchanged" in r for r in profile["reasons"])


def test_negative_invalid_entries_and_high_priority_on_independent_warnings():
    centres_df = _make_centres_df(["AWC-BAD"])
    rows = []
    seq = 1
    # 10 children x 3 visits = 30 records:
    # - 1 negative weight (invalid entry warning)
    # - non-rounded repeated weights (12.34 across visits -> repetition warning)
    for ch in range(1, 11):
        for v in range(1, 4):
            w = -1.5 if (ch == 1 and v == 3) else round(9.14 + ch * 0.71, 2)
            rows.append(
                {
                    "id": seq,
                    "centre_id": 1,
                    "child_id": ch,
                    "visit_index": v,
                    "age_months": 12 + ch * 2 + v,
                    "weight_kg": w,
                    "height_cm": 78.0 + ch,
                    "is_missing": False,
                }
            )
            seq += 1

    result = evaluate_all_centres(centres_df, pd.DataFrame(rows))
    profile = result["centres"][0]

    assert profile["metrics"]["invalid_or_negative_count"] == 1
    assert profile["independent_warning_count"] >= 2
    assert profile["priority"] == PRIORITY_HIGH


def test_quality_endpoints_on_synthetic_data_including_awc_021():
    # Generate a 22-centre subset (includes AWC-001..AWC-020 routine + AWC-021 mixed demo + AWC-022 rounding)
    dataset = generate_synthetic_dataset(seed=42, num_centres=22, children_per_centre=60)
    app = create_app(config_name="testing")
    with app.app_context():
        load_synthetic_data_to_db(dataset, reset=True)

    client = app.test_client()

    summary_resp = client.get("/api/quality/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.get_json()
    assert summary["total_centres"] == 22
    assert summary["total_measurement_slots"] == 22 * 60 * 6

    centres_resp = client.get("/api/quality/centres")
    assert centres_resp.status_code == 200
    centres_data = centres_resp.get_json()
    assert centres_data["count"] == 22

    # Fetch AWC-021 by centre_code
    awc21_resp = client.get("/api/quality/centres/AWC-021")
    assert awc21_resp.status_code == 200
    awc21 = awc21_resp.get_json()["centre"]
    assert awc21["centre_code"] == "AWC-021"
    assert awc21["priority"] == PRIORITY_HIGH
    assert awc21["independent_warning_count"] >= 2
    assert len(awc21["reasons"]) >= 2
    assert len(awc21["recommended_actions"]) >= 1

    # Fetch AWC-022 by numeric id (22) -> Review (rounding without double-counting)
    awc22_resp = client.get("/api/quality/centres/22")
    assert awc22_resp.status_code == 200
    awc22 = awc22_resp.get_json()["centre"]
    assert awc22["centre_code"] == "AWC-022"
    assert awc22["priority"] == PRIORITY_REVIEW

    # Unknown centre returns consistent JSON 404
    missing_resp = client.get("/api/quality/centres/AWC-999")
    assert missing_resp.status_code == 404
    assert missing_resp.get_json()["error"]["code"] == "centre_not_found"


def test_configurable_thresholds_respected(app):
    with app.app_context():
        centre = AnganwadiCentre(centre_code="AWC-CFG", centre_name="Config Test", sector_name="S1")
        db.session.add(centre)
        db.session.flush()
        for idx in range(10):
            ch = Child(
                child_code=f"SYN-CFG-{idx}",
                centre_id=centre.id,
                full_name=f"Cfg Child {idx}",
                sex="F",
                age_months_at_baseline=20 + idx,
                baseline_nutrition_status="NORMAL",
            )
            db.session.add(ch)
            db.session.flush()
            # 2 of 10 = 20% rounded
            w = 10.0 if idx < 2 else round(8.23 + idx * 0.57, 2)
            db.session.add(
                Measurement(
                    measurement_code=f"SYN-M-CFG-{idx}",
                    child_id=ch.id,
                    centre_id=centre.id,
                    visit_month="2026-12",
                    visit_index=1,
                    scheduled_date=date(2026, 12, 15),
                    measurement_date=date(2026, 12, 15),
                    age_months=20 + idx,
                    weight_kg=w,
                    height_cm=80.0 + idx,
                    is_missing=False,
                )
            )
        db.session.commit()

    # Override rounding threshold down to 15% so 20% triggers Review.
    app.config["QUALITY_ROUNDING_THRESHOLD_PCT"] = 15.0
    client = app.test_client()
    resp = client.get("/api/quality/centres/AWC-CFG")
    assert resp.status_code == 200
    assert resp.get_json()["centre"]["priority"] == PRIORITY_REVIEW


def test_quality_engine_never_references_evaluation_labels():
    engine_src = Path(__file__).resolve().parent.parent / "app" / "analytics" / "quality_engine.py"
    service_src = Path(__file__).resolve().parent.parent / "app" / "services" / "quality_service.py"
    combined = engine_src.read_text(encoding="utf-8") + service_src.read_text(encoding="utf-8")
    assert "injected_error_labels" not in combined
    assert "data/evaluation" not in combined


def test_phase3_structured_indicators_visualisations_and_mad_safeguard():
    dataset = generate_synthetic_dataset(seed=42, num_centres=30, children_per_centre=60)
    app = create_app(config_name="testing")
    with app.app_context():
        load_synthetic_data_to_db(dataset, reset=True)

    client = app.test_client()
    res = client.get("/api/quality/centres").get_json()
    by_code = {c["centre_code"]: c for c in res["centres"]}

    # Preserve exact priority counts across 30 centres (1 High, 6 Review, 23 Routine)
    counts = {}
    for c in res["centres"]:
        counts[c["priority"]] = counts.get(c["priority"], 0) + 1
    assert counts == {PRIORITY_HIGH: 1, PRIORITY_REVIEW: 6, PRIORITY_ROUTINE: 23}

    awc21 = by_code["AWC-021"]
    assert awc21["priority"] == PRIORITY_HIGH
    # Small-MAD floor prevents extreme >40 Z-scores while still cleanly flagging AWC-021 (>= 4.0)
    assert 4.0 <= awc21["peer_comparison"]["rounding_modified_z"] < 15.0
    assert 4.0 <= awc21["peer_comparison"]["repeated_modified_z"] < 20.0
    assert awc21["peer_comparison"]["raw_repeated_modified_z"] > 40.0

    # Structured indicators must expose required metadata fields
    assert len(awc21["indicators"]) == 6
    for ind in awc21["indicators"]:
        for key in (
            "key",
            "label",
            "value",
            "numerator",
            "denominator",
            "reporting_period",
            "threshold",
            "explanation",
            "recommended_action",
            "limitations",
        ):
            assert key in ind

    # Visualisations: 10 terminal digits, device precision, WHO WHZ distribution
    vis = awc21["visualisations"]
    assert len(vis["terminal_digit_histogram"]) == 10
    assert sum(b["count"] for b in vis["terminal_digit_histogram"]) == awc21["metrics"]["plausible_count"]
    assert vis["device_precision"]["estimated_step_kg"] == 0.01
    assert vis["whz_distribution"]["valid_whz_count"] > 300
    assert len(vis["whz_distribution"]["bins"]) == 7

    # AWC-027 narrow distribution also reflected in terminal digit chi2 and WHZ SD
    awc27 = by_code["AWC-027"]
    assert awc27["priority"] == PRIORITY_REVIEW
    assert awc27["metrics"]["terminal_digit_chi2"] > 100
    assert awc27["metrics"]["whz_std"] > 1.55


def test_device_precision_01kg_and_justified_exclusions_in_missingness(app):
    from app.models.workflow import Exclusion

    with app.app_context():
        c = AnganwadiCentre(centre_code="AWC-EX", centre_name="Exclusion Test", sector_name="S1")
        db.session.add(c)
        db.session.flush()
        for i in range(10):
            ch = Child(
                child_code=f"SYN-EX-{i}",
                centre_id=c.id,
                full_name=f"Ex Child {i}",
                sex="M",
                age_months_at_baseline=24 + i,
                baseline_nutrition_status="NORMAL",
            )
            db.session.add(ch)
            db.session.flush()
            # Child 0 and 1 have missed measurement, but child 0 has active migration exclusion
            is_miss = i < 2
            db.session.add(
                Measurement(
                    measurement_code=f"SYN-M-EX-{i}",
                    child_id=ch.id,
                    centre_id=c.id,
                    visit_month="2026-12",
                    visit_index=1,
                    scheduled_date=date(2026, 12, 15),
                    measurement_date=None if is_miss else date(2026, 12, 15),
                    age_months=24 + i,
                    weight_kg=None if is_miss else round(11.1 + i * 0.3, 1),
                    height_cm=None if is_miss else 86.0 + i,
                    is_missing=is_miss,
                )
            )
            if i == 0:
                db.session.add(Exclusion(child_id=ch.id, kind="migration", start=date(2026, 12, 1)))
        db.session.commit()

    client = app.test_client()
    prof = client.get("/api/quality/centres/AWC-EX").get_json()["centre"]
    assert prof["metrics"]["raw_missing_count"] == 2
    assert prof["metrics"]["excluded_missing_count"] == 1
    assert prof["metrics"]["missing_count"] == 1
    assert prof["metrics"]["effective_measurement_slots"] == 9
    assert prof["visualisations"]["device_precision"]["estimated_step_kg"] == 0.1
