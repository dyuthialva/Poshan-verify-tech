"""Service layer bridging SQLite models with the Layer 1 statistical engine."""

from __future__ import annotations

import pandas as pd
from flask import current_app

from app.analytics.quality_engine import QualityThresholds, evaluate_all_centres
from app.models import AnganwadiCentre, Child, Measurement
from app.models.workflow import Exclusion
from app.utils.errors import AppError


def _load_thresholds_from_config() -> QualityThresholds:
    cfg = current_app.config if current_app else {}
    return QualityThresholds(
        min_records_for_scoring=int(cfg.get("QUALITY_MIN_RECORDS", 10)),
        rounding_threshold_pct=float(cfg.get("QUALITY_ROUNDING_THRESHOLD_PCT", 40.0)),
        repetition_threshold_pct=float(cfg.get("QUALITY_REPETITION_THRESHOLD_PCT", 30.0)),
        missing_threshold_pct=float(cfg.get("QUALITY_MISSING_THRESHOLD_PCT", 10.0)),
        peer_mad_z_threshold=float(cfg.get("QUALITY_PEER_MAD_Z_THRESHOLD", 4.0)),
        min_weight_std_kg=float(cfg.get("QUALITY_MIN_WEIGHT_STD_KG", 1.70)),
        scale_shift_threshold_kg=float(cfg.get("QUALITY_SCALE_SHIFT_THRESHOLD_KG", 0.28)),
        min_mad_pct=float(cfg.get("QUALITY_MIN_MAD_PCT", 1.5)),
        min_mad_kg=float(cfg.get("QUALITY_MIN_MAD_KG", 0.08)),
        who_implausible_threshold_pct=float(cfg.get("QUALITY_WHO_IMPLAUSIBLE_PCT", 5.0)),
        min_whz_std=float(cfg.get("QUALITY_MIN_WHZ_STD", 0.65)),
        max_whz_std=float(cfg.get("QUALITY_MAX_WHZ_STD", 1.55)),
    )


def _fetch_operational_dataframes() -> tuple[pd.DataFrame, pd.DataFrame]:
    centres = [c.to_dict() for c in AnganwadiCentre.query.order_by(AnganwadiCentre.centre_code).all()]
    sex_by_child = {ch.id: ch.sex for ch in Child.query.all()}
    exclusions_by_child: dict[int, list[Exclusion]] = {}
    for ex in Exclusion.query.all():
        if ex.revoked_at is None:
            exclusions_by_child.setdefault(ex.child_id, []).append(ex)

    measurements = []
    for m in Measurement.query.all():
        sched = m.scheduled_date
        is_excluded = any(
            ex.start <= sched and (ex.end is None or sched <= ex.end)
            for ex in exclusions_by_child.get(m.child_id, [])
        )
        measurements.append(
            {
                "id": m.id,
                "centre_id": m.centre_id,
                "child_id": m.child_id,
                "sex": sex_by_child.get(m.child_id),
                "visit_index": m.visit_index,
                "visit_month": m.visit_month,
                "scheduled_date": m.scheduled_date,
                "age_months": m.age_months,
                "weight_kg": m.weight_kg,
                "height_cm": m.height_cm,
                "is_missing": m.is_missing,
                "is_excluded": is_excluded,
            }
        )
    return pd.DataFrame(centres), pd.DataFrame(measurements)


def get_all_centre_quality_profiles(priority_filter: str | None = None) -> dict:
    """Calculate and return quality profiles for all Anganwadi centres."""
    centres_df, measurements_df = _fetch_operational_dataframes()
    result = evaluate_all_centres(centres_df, measurements_df, thresholds=_load_thresholds_from_config())
    centres = result["centres"]
    if priority_filter:
        normalized = priority_filter.strip().lower()
        centres = [c for c in centres if c["priority"].lower() == normalized]
    return {
        "count": len(centres),
        "centres": centres,
        "peer_benchmarks": result["summary"]["peer_benchmarks"],
        "thresholds_used": result["summary"]["thresholds_used"],
    }


def get_centre_quality_profile(centre_identifier: str) -> dict:
    """Return calculated quality profile for a single centre (by numeric id or centre_code)."""
    target_id: int | None = None
    target_code: str | None = None
    if centre_identifier.isdigit():
        target_id = int(centre_identifier)
    else:
        target_code = centre_identifier.strip().upper()

    centres_df, measurements_df = _fetch_operational_dataframes()
    result = evaluate_all_centres(centres_df, measurements_df, thresholds=_load_thresholds_from_config())

    for profile in result["centres"]:
        if (target_id is not None and profile["centre_id"] == target_id) or (
            target_code is not None and profile["centre_code"].upper() == target_code
        ):
            return {
                "centre": profile,
                "peer_benchmarks": result["summary"]["peer_benchmarks"],
                "thresholds_used": result["summary"]["thresholds_used"],
            }

    raise AppError(
        f"Anganwadi centre '{centre_identifier}' was not found.",
        status_code=404,
        code="centre_not_found",
    )


def get_quality_summary() -> dict:
    """Return overall calculated Layer 1 quality summary across all centres."""
    centres_df, measurements_df = _fetch_operational_dataframes()
    result = evaluate_all_centres(centres_df, measurements_df, thresholds=_load_thresholds_from_config())
    return result["summary"]
