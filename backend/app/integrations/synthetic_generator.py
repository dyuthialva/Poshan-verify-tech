"""Reproducible synthetic dataset generator and loader for Poshan Verify.

All generated identifiers and values are 100% synthetic.
Injected error/scenario labels are written ONLY to data/evaluation/ and are
never stored in operational SQLite tables or operational synthetic CSVs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from app.config import PROJECT_ROOT
from app.extensions import db
from app.models import (
    AnganwadiCentre,
    Child,
    FollowUpCase,
    Measurement,
    Referral,
    SupervisoryVisit,
    VerificationRecord,
)

DEFAULT_SEED = 42
DATA_SOURCE_LABEL = "SYNTHETIC_POSHAN_DEMO"
VISIT_DATES = [
    date(2026, 7, 15),
    date(2026, 8, 15),
    date(2026, 9, 15),
    date(2026, 10, 15),
    date(2026, 11, 15),
    date(2026, 12, 15),
]

SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic"
EVALUATION_DIR = PROJECT_ROOT / "data" / "evaluation"

FEMALE_NAMES = ["Ananya", "Kavya", "Diya", "Meera", "Saanvi", "Riya", "Pooja", "Neha"]
MALE_NAMES = ["Aarav", "Vivaan", "Aditya", "Rohan", "Kabir", "Ishaan", "Arjun", "Siddharth"]
SECTOR_NAMES = [
    "Sector North-1",
    "Sector North-2",
    "Sector Central-1",
    "Sector South-1",
    "Sector East-1",
]


@dataclass
class GeneratedDataset:
    """Container for generated operational tables and isolated evaluation labels."""

    centres_df: pd.DataFrame
    children_df: pd.DataFrame
    measurements_df: pd.DataFrame
    referrals_df: pd.DataFrame
    evaluation_labels_df: pd.DataFrame
    summary: dict


def _baseline_anthropometry(age_months: int, sex: str, status: str, rng: np.random.Generator) -> tuple[float, float]:
    """Generate a smooth synthetic baseline weight (kg) and height (cm)."""
    sex_w_offset = 0.25 if sex == "M" else 0.0
    sex_h_offset = 0.8 if sex == "M" else 0.0

    expected_w = 5.4 + 0.19 * age_months - 0.00055 * (age_months ** 2) + sex_w_offset
    expected_h = 62.0 + 0.85 * age_months - 0.0028 * (age_months ** 2) + sex_h_offset

    if status == "MAM":
        expected_w -= 1.15
    elif status == "SAM":
        expected_w -= 1.95

    weight = float(np.clip(expected_w + rng.normal(0.0, 0.45), 4.2, 22.0))
    height = float(np.clip(expected_h + rng.normal(0.0, 1.6), 55.0, 116.0))
    return round(weight, 2), round(height, 1)


def _centre_primary_scenario(centre_code: str) -> str:
    """Assign high-level scenario profile per centre while keeping most healthy."""
    mapping = {
        "AWC-021": "MIXED_ERROR_DEMO",
        "AWC-022": "EXCESSIVE_ROUNDING",
        "AWC-023": "EXCESSIVE_ROUNDING",
        "AWC-024": "REPEATED_WEIGHTS",
        "AWC-025": "SCALE_BIAS_PLUS_0_3",
        "AWC-026": "SCALE_BIAS_PLUS_0_3",
        "AWC-027": "UNUSUALLY_SIMILAR",
        "AWC-028": "MISSING_MEASUREMENTS",
        "AWC-029": "PREVIOUSLY_SAM_MAM",
        "AWC-030": "DECLINING_GROWTH",
    }
    return mapping.get(centre_code, "NORMAL")


def _child_scenario_for_centre(
    centre_scenario: str,
    local_idx: int,
    rng: np.random.Generator,
) -> str:
    """Assign per-child synthetic scenario within a centre."""
    if centre_scenario == "MIXED_ERROR_DEMO":
        # AWC-021 combines all error & clinical patterns cleanly for demonstration.
        if local_idx < 12:
            return "EXCESSIVE_ROUNDING"
        if local_idx < 22:
            return "REPEATED_WEIGHTS"
        if local_idx < 32:
            return "SCALE_BIAS_PLUS_0_3"
        if local_idx < 40:
            return "UNUSUALLY_SIMILAR"
        if local_idx < 48:
            return "MISSING_MEASUREMENTS"
        if local_idx < 54:
            return "DECLINING_GROWTH"
        return "NORMAL"

    if centre_scenario == "EXCESSIVE_ROUNDING":
        return "EXCESSIVE_ROUNDING" if local_idx < 48 else "NORMAL"
    if centre_scenario == "REPEATED_WEIGHTS":
        return "REPEATED_WEIGHTS" if local_idx < 40 else "NORMAL"
    if centre_scenario == "SCALE_BIAS_PLUS_0_3":
        return "SCALE_BIAS_PLUS_0_3" if local_idx < 54 else "NORMAL"
    if centre_scenario == "UNUSUALLY_SIMILAR":
        return "UNUSUALLY_SIMILAR" if local_idx < 45 else "NORMAL"
    if centre_scenario == "MISSING_MEASUREMENTS":
        return "MISSING_MEASUREMENTS" if local_idx < 30 else "NORMAL"
    if centre_scenario == "DECLINING_GROWTH":
        return "DECLINING_GROWTH" if local_idx < 22 else "NORMAL"

    # Normal and PREVIOUSLY_SAM_MAM centres still contain occasional natural decline/missingness.
    roll = rng.random()
    if roll < 0.025:
        return "DECLINING_GROWTH"
    if roll < 0.055:
        return "MISSING_MEASUREMENTS"
    return "NORMAL"


def generate_synthetic_dataset(
    seed: int = DEFAULT_SEED,
    num_centres: int = 30,
    children_per_centre: int = 60,
) -> GeneratedDataset:
    """Generate synthetic centres, children, 6-month measurements, and isolated eval labels."""
    rng = np.random.default_rng(seed)

    centres_rows: list[dict] = []
    children_rows: list[dict] = []
    measurement_rows: list[dict] = []
    eval_rows: list[dict] = []

    child_seq = 1
    meas_seq = 1

    for c_idx in range(1, num_centres + 1):
        centre_code = f"AWC-{c_idx:03d}"
        centre_scenario = _centre_primary_scenario(centre_code)
        centres_rows.append(
            {
                "centre_code": centre_code,
                "centre_name": f"Pragati Demo {centre_code}",
                "sector_name": SECTOR_NAMES[(c_idx - 1) % len(SECTOR_NAMES)],
                "block_name": "Pragati Demo Block",
                "target_children_count": children_per_centre,
                "is_synthetic": True,
                "data_source": DATA_SOURCE_LABEL,
            }
        )

        for local_idx in range(children_per_centre):
            child_code = f"SYN-CH-{child_seq:04d}"
            sex = "F" if rng.random() < 0.5 else "M"
            first_name = (
                FEMALE_NAMES[child_seq % len(FEMALE_NAMES)]
                if sex == "F"
                else MALE_NAMES[child_seq % len(MALE_NAMES)]
            )
            full_name = f"{first_name} Demo-{child_seq:04d}"
            age_baseline = int(rng.integers(6, 53))

            scenario = _child_scenario_for_centre(centre_scenario, local_idx, rng)

            # Determine baseline nutrition status (higher SAM/MAM share in AWC-029 & AWC-021).
            if centre_scenario == "PREVIOUSLY_SAM_MAM" and local_idx < 28:
                baseline_status = "SAM" if local_idx < 10 else "MAM"
            elif centre_scenario == "MIXED_ERROR_DEMO" and 40 <= local_idx < 54:
                baseline_status = "SAM" if local_idx in (41, 49, 50) else "MAM"
            elif scenario == "MISSING_MEASUREMENTS" and local_idx % 3 == 0:
                baseline_status = "SAM" if local_idx % 6 == 0 else "MAM"
            else:
                vuln_roll = rng.random()
                if vuln_roll < 0.04:
                    baseline_status = "SAM"
                elif vuln_roll < 0.14:
                    baseline_status = "MAM"
                else:
                    baseline_status = "NORMAL"

            # Small number of children carry urgent pre-existing clinical alerts for Layer 2 bypass testing.
            has_urgent_alert = bool(
                (baseline_status == "SAM" and scenario == "DECLINING_GROWTH")
                or (centre_code == "AWC-021" and local_idx in (49, 50))
                or (centre_code == "AWC-029" and local_idx in (0, 1))
            )
            urgent_note = (
                "Synthetic urgent clinical alert: severe acute weight drop flagged prior to verification"
                if has_urgent_alert
                else None
            )

            children_rows.append(
                {
                    "child_code": child_code,
                    "centre_code": centre_code,
                    "full_name": full_name,
                    "sex": sex,
                    "age_months_at_baseline": age_baseline,
                    "baseline_nutrition_status": baseline_status,
                    "has_urgent_clinical_alert": has_urgent_alert,
                    "urgent_alert_note": urgent_note,
                    "is_synthetic": True,
                    "data_source": DATA_SOURCE_LABEL,
                }
            )

            true_w, true_h = _baseline_anthropometry(age_baseline, sex, baseline_status, rng)
            prev_reported_w: float | None = None

            for visit_idx, scheduled_dt in enumerate(VISIT_DATES, start=1):
                meas_code = f"SYN-M-{meas_seq:05d}"
                visit_month = scheduled_dt.strftime("%Y-%m")
                age_m = age_baseline + (visit_idx - 1)

                if visit_idx > 1:
                    monthly_h_gain = 0.72 if age_m < 24 else 0.52
                    true_h = round(true_h + monthly_h_gain + float(rng.normal(0.0, 0.15)), 1)

                    if scenario == "DECLINING_GROWTH" and visit_idx >= 3:
                        # Realistic faltering / downward weight trend over recent months.
                        true_w = round(max(3.8, true_w - float(rng.uniform(0.18, 0.36))), 2)
                    else:
                        monthly_w_gain = 0.18 if age_m < 24 else 0.14
                        true_w = round(true_w + monthly_w_gain + float(rng.normal(0.0, 0.05)), 2)

                # Decide whether this scheduled visit is missed.
                is_missing = False
                if scenario == "MISSING_MEASUREMENTS" and visit_idx in (4, 5, 6) and rng.random() < 0.65:
                    is_missing = True
                elif scenario == "NORMAL" and rng.random() < 0.015:
                    is_missing = True

                reported_w: float | None = None
                reported_h: float | None = None
                meas_dt: date | None = None
                injected_label = "NORMAL"
                injected_note = "Routine synthetic measurement"

                if is_missing:
                    injected_label = "MISSING_MEASUREMENT"
                    injected_note = f"Missed visit (baseline={baseline_status})"
                else:
                    meas_dt = scheduled_dt
                    w_val = true_w + float(rng.normal(0.0, 0.04))
                    h_val = true_h + float(rng.normal(0.0, 0.2))

                    if scenario == "EXCESSIVE_ROUNDING" and rng.random() < 0.85:
                        # Heap decimal weights onto .0 or .5 and heights onto integer cm.
                        w_val = round(w_val * 2.0) / 2.0
                        h_val = round(h_val, 0)
                        injected_label = "EXCESSIVE_ROUNDING"
                        injected_note = "Rounded weight to nearest 0.5 kg and height to whole cm"
                    elif scenario == "REPEATED_WEIGHTS" and prev_reported_w is not None and visit_idx >= 3:
                        w_val = prev_reported_w
                        injected_label = "REPEATED_WEIGHT"
                        injected_note = "Repeated exact weight from previous monthly visit"
                    elif scenario == "SCALE_BIAS_PLUS_0_3":
                        w_val = w_val + 0.30
                        injected_label = "SCALE_BIAS_PLUS_0_3"
                        injected_note = "Systematic +0.3 kg weighing scale calibration bias"
                    elif scenario == "UNUSUALLY_SIMILAR" and visit_idx >= 3:
                        # Cluster weights artificially close to 10.30 kg regardless of child age.
                        w_val = 10.30 + float(rng.uniform(-0.04, 0.04))
                        injected_label = "UNUSUALLY_SIMILAR"
                        injected_note = "Artificially narrow cluster around 10.30 kg"
                    elif scenario == "DECLINING_GROWTH" and visit_idx >= 3:
                        injected_label = "DECLINING_GROWTH"
                        injected_note = "True declining weight trajectory over months 3-6"
                    elif baseline_status in ("SAM", "MAM"):
                        injected_label = f"PREVIOUSLY_{baseline_status}"
                        injected_note = f"Child entered cohort with {baseline_status} status"

                    reported_w = round(w_val, 2)
                    reported_h = round(h_val, 1)
                    prev_reported_w = reported_w

                measurement_rows.append(
                    {
                        "measurement_code": meas_code,
                        "child_code": child_code,
                        "centre_code": centre_code,
                        "visit_month": visit_month,
                        "visit_index": visit_idx,
                        "scheduled_date": scheduled_dt.isoformat(),
                        "measurement_date": meas_dt.isoformat() if meas_dt else None,
                        "age_months": age_m,
                        "weight_kg": reported_w,
                        "height_cm": reported_h,
                        "is_missing": is_missing,
                        "is_synthetic": True,
                        "data_source": DATA_SOURCE_LABEL,
                    }
                )

                is_error_injected = injected_label in {
                    "EXCESSIVE_ROUNDING",
                    "REPEATED_WEIGHT",
                    "SCALE_BIAS_PLUS_0_3",
                    "UNUSUALLY_SIMILAR",
                    "MISSING_MEASUREMENT",
                }
                eval_rows.append(
                    {
                        "measurement_code": meas_code,
                        "centre_code": centre_code,
                        "child_code": child_code,
                        "visit_month": visit_month,
                        "centre_scenario": centre_scenario,
                        "child_scenario": scenario,
                        "injected_label": injected_label,
                        "is_error_injected": is_error_injected,
                        "baseline_nutrition_status": baseline_status,
                        "notes": injected_note,
                    }
                )

                meas_seq += 1
            child_seq += 1

    centres_df = pd.DataFrame(centres_rows)
    children_df = pd.DataFrame(children_rows)
    measurements_df = pd.DataFrame(measurement_rows)
    evaluation_labels_df = pd.DataFrame(eval_rows)

    # Generate deterministic synthetic pre-existing tracker referrals for urgent children.
    urgent_children = children_df[children_df["has_urgent_clinical_alert"]].head(10)
    referral_rows: list[dict] = []
    facility_cycle = [("NRC", "Pragati Demo Nutrition Rehabilitation Centre"), ("PHC", "Sector Demo Primary Health Centre")]
    for ref_idx, row in enumerate(urgent_children.to_dict(orient="records"), start=1):
        fac_type, fac_name = facility_cycle[(ref_idx - 1) % len(facility_cycle)]
        referral_rows.append(
            {
                "referral_code": f"SYN-REF-{ref_idx:04d}",
                "child_code": row["child_code"],
                "centre_code": row["centre_code"],
                "facility_type": fac_type,
                "facility_name": fac_name,
                "reason": row["urgent_alert_note"] or "Synthetic urgent SAM follow-up referral",
                "status": "PENDING",
                "referred_date": VISIT_DATES[-1].isoformat(),
                "notes": "Pre-existing synthetic tracker referral record",
                "is_synthetic": True,
                "data_source": DATA_SOURCE_LABEL,
            }
        )
    referrals_df = pd.DataFrame(
        referral_rows,
        columns=[
            "referral_code",
            "child_code",
            "centre_code",
            "facility_type",
            "facility_name",
            "reason",
            "status",
            "referred_date",
            "notes",
            "is_synthetic",
            "data_source",
        ],
    )

    summary = {
        "seed": seed,
        "data_source": DATA_SOURCE_LABEL,
        "centres_count": int(len(centres_df)),
        "children_count": int(len(children_df)),
        "potential_measurements_count": int(len(measurements_df)),
        "recorded_measurements_count": int((~measurements_df["is_missing"]).sum()),
        "missing_measurements_count": int(measurements_df["is_missing"].sum()),
        "referrals_count": int(len(referrals_df)),
        "baseline_nutrition_counts": children_df["baseline_nutrition_status"].value_counts().to_dict(),
        "urgent_clinical_alerts_count": int(children_df["has_urgent_clinical_alert"].sum()),
        "evaluation_label_counts": evaluation_labels_df["injected_label"].value_counts().to_dict(),
        "awc_021_label_counts": (
            evaluation_labels_df[evaluation_labels_df["centre_code"] == "AWC-021"]["injected_label"]
            .value_counts()
            .to_dict()
        ),
    }

    return GeneratedDataset(
        centres_df=centres_df,
        children_df=children_df,
        measurements_df=measurements_df,
        referrals_df=referrals_df,
        evaluation_labels_df=evaluation_labels_df,
        summary=summary,
    )


def save_synthetic_files(
    dataset: GeneratedDataset,
    synthetic_dir: Path = SYNTHETIC_DIR,
    evaluation_dir: Path = EVALUATION_DIR,
) -> dict[str, Path]:
    """Write operational synthetic CSVs and isolated evaluation manifests to disk."""
    synthetic_dir.mkdir(parents=True, exist_ok=True)
    evaluation_dir.mkdir(parents=True, exist_ok=True)

    centres_path = synthetic_dir / "centres.csv"
    children_path = synthetic_dir / "children.csv"
    measurements_path = synthetic_dir / "measurements.csv"
    referrals_path = synthetic_dir / "referrals.csv"
    eval_labels_path = evaluation_dir / "injected_error_labels.csv"
    summary_path = evaluation_dir / "generation_summary.json"

    dataset.centres_df.to_csv(centres_path, index=False)
    dataset.children_df.to_csv(children_path, index=False)
    dataset.measurements_df.to_csv(measurements_path, index=False)
    dataset.referrals_df.to_csv(referrals_path, index=False)
    dataset.evaluation_labels_df.to_csv(eval_labels_path, index=False)
    summary_path.write_text(json.dumps(dataset.summary, indent=2), encoding="utf-8")

    return {
        "centres_csv": centres_path,
        "children_csv": children_path,
        "measurements_csv": measurements_path,
        "referrals_csv": referrals_path,
        "evaluation_labels_csv": eval_labels_path,
        "summary_json": summary_path,
    }


def load_synthetic_data_to_db(dataset: GeneratedDataset, reset: bool = False) -> dict[str, int]:
    """Load generated synthetic centres, children, and measurements into SQLite."""
    existing_centres = AnganwadiCentre.query.count()
    if existing_centres > 0 and not reset:
        return {
            "centres": AnganwadiCentre.query.count(),
            "children": Child.query.count(),
            "measurements": Measurement.query.count(),
            "skipped": 1,
        }

    if reset:
        # Delete child/dependent records in dependency-safe order before reloading.
        from app.models.workflow import CaseEvent, Exclusion
        CaseEvent.query.delete()
        Exclusion.query.delete()
        Referral.query.delete()
        FollowUpCase.query.delete()
        VerificationRecord.query.delete()
        SupervisoryVisit.query.delete()
        Measurement.query.delete()
        Child.query.delete()
        AnganwadiCentre.query.delete()
        db.session.commit()

    centre_objects = [
        AnganwadiCentre(
            centre_code=row["centre_code"],
            centre_name=row["centre_name"],
            sector_name=row["sector_name"],
            block_name=row["block_name"],
            target_children_count=int(row["target_children_count"]),
            is_synthetic=bool(row["is_synthetic"]),
            data_source=row["data_source"],
        )
        for row in dataset.centres_df.to_dict(orient="records")
    ]
    db.session.add_all(centre_objects)
    db.session.flush()

    centre_id_map = {c.centre_code: c.id for c in centre_objects}

    child_objects = [
        Child(
            child_code=row["child_code"],
            centre_id=centre_id_map[row["centre_code"]],
            full_name=row["full_name"],
            sex=row["sex"],
            age_months_at_baseline=int(row["age_months_at_baseline"]),
            baseline_nutrition_status=row["baseline_nutrition_status"],
            has_urgent_clinical_alert=bool(row["has_urgent_clinical_alert"]),
            urgent_alert_note=row["urgent_alert_note"] if pd.notna(row["urgent_alert_note"]) else None,
            is_synthetic=bool(row["is_synthetic"]),
            data_source=row["data_source"],
        )
        for row in dataset.children_df.to_dict(orient="records")
    ]
    db.session.add_all(child_objects)
    db.session.flush()

    child_id_map = {ch.child_code: ch.id for ch in child_objects}

    measurement_objects = [
        Measurement(
            measurement_code=row["measurement_code"],
            child_id=child_id_map[row["child_code"]],
            centre_id=centre_id_map[row["centre_code"]],
            visit_month=row["visit_month"],
            visit_index=int(row["visit_index"]),
            scheduled_date=date.fromisoformat(row["scheduled_date"]),
            measurement_date=(
                date.fromisoformat(row["measurement_date"])
                if pd.notna(row["measurement_date"]) and row["measurement_date"] is not None
                else None
            ),
            age_months=int(row["age_months"]),
            weight_kg=float(row["weight_kg"]) if pd.notna(row["weight_kg"]) else None,
            height_cm=float(row["height_cm"]) if pd.notna(row["height_cm"]) else None,
            is_missing=bool(row["is_missing"]),
            is_synthetic=bool(row["is_synthetic"]),
            data_source=row["data_source"],
        )
        for row in dataset.measurements_df.to_dict(orient="records")
    ]
    db.session.bulk_save_objects(measurement_objects)
    db.session.commit()

    return {
        "centres": AnganwadiCentre.query.count(),
        "children": Child.query.count(),
        "measurements": Measurement.query.count(),
        "skipped": 0,
    }
