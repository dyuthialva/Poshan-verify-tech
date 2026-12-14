"""Layer 1 statistical verification engine (VERIFY).

Uses Python, Pandas, NumPy, and SciPy to compute explainable, non-punitive
centre-level data quality profiles. Never accesses hidden evaluation labels.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.stats import median_abs_deviation

PRIORITY_ROUTINE = "Routine"
PRIORITY_REVIEW = "Review"
PRIORITY_HIGH = "High priority"
PRIORITY_INSUFFICIENT = "Insufficient data"


@dataclass(frozen=True)
class QualityThresholds:
    """Configurable illustrative thresholds for Layer 1 quality screening."""

    min_records_for_scoring: int = 10
    min_comparable_pairs: int = 5
    rounding_threshold_pct: float = 40.0
    repetition_threshold_pct: float = 30.0
    missing_threshold_pct: float = 10.0
    peer_mad_z_threshold: float = 4.0
    peer_rounding_min_pct: float = 15.0
    peer_repetition_min_pct: float = 15.0
    peer_missing_min_pct: float = 8.0
    min_weight_std_kg: float = 1.70
    scale_shift_threshold_kg: float = 0.28
    # Basic physical sanity bounds only (advanced WHO Z-scores reserved for future scope).
    min_valid_weight_kg: float = 1.0
    max_valid_weight_kg: float = 60.0
    min_valid_height_cm: float = 30.0
    max_valid_height_cm: float = 160.0


def _safe_float(val: object, digits: int = 2) -> float | None:
    if val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))):
        return None
    return round(float(val), digits)


def _compute_peer_reference(values: list[float]) -> dict[str, float | int]:
    """Compute robust peer median and MAD safely for small samples or zero MAD."""
    clean = [float(v) for v in values if v is not None and not np.isnan(v)]
    if not clean:
        return {"count": 0, "median": 0.0, "mad": 0.0}
    arr = np.asarray(clean, dtype=float)
    med = float(np.median(arr))
    mad = float(median_abs_deviation(arr, scale=1.0)) if len(arr) >= 2 else 0.0
    return {"count": len(clean), "median": round(med, 3), "mad": round(mad, 3)}


def _modified_z(value: float | None, peer_ref: dict[str, float | int]) -> float | None:
    """Compute robust modified Z-score handling small samples and zero MAD safely."""
    if value is None or peer_ref["count"] < 3:
        return None
    mad = float(peer_ref["mad"])
    if mad <= 1e-9:
        return None
    return round(0.6745 * (float(value) - float(peer_ref["median"])) / mad, 2)


def _is_half_kg_rounded(weights: pd.Series, precision_decimals: int = 2) -> pd.Series:
    """Check whether weights end in .0 or .5 kg at the given equipment precision."""
    rounded = np.round(weights.astype(float), precision_decimals)
    return np.abs(rounded * 2.0 - np.round(rounded * 2.0)) < 1e-6


def evaluate_all_centres(
    centres_df: pd.DataFrame,
    measurements_df: pd.DataFrame,
    thresholds: QualityThresholds | None = None,
) -> dict:
    """Compute Layer 1 statistical metrics, peer comparisons, priorities, and explanations."""
    cfg = thresholds or QualityThresholds()

    if centres_df.empty:
        return {
            "centres": [],
            "summary": {
                "total_centres": 0,
                "priority_counts": {
                    PRIORITY_HIGH: 0,
                    PRIORITY_REVIEW: 0,
                    PRIORITY_ROUTINE: 0,
                    PRIORITY_INSUFFICIENT: 0,
                },
                "total_measurement_slots": 0,
                "total_recorded_measurements": 0,
                "total_missing_measurements": 0,
                "peer_benchmarks": {},
                "thresholds_used": asdict(cfg),
            },
        }

    # Precompute global 6-month age-band median weight for peer scale-shift comparison.
    age_band_medians: dict[int, float] = {}
    if not measurements_df.empty:
        valid_mask = (
            (~measurements_df["is_missing"].astype(bool))
            & measurements_df["weight_kg"].notna()
            & (measurements_df["weight_kg"] > 0)
        )
        valid_global = measurements_df[valid_mask].copy()
        if not valid_global.empty:
            valid_global["age_band"] = (valid_global["age_months"].astype(int) // 6) * 6
            age_band_medians = valid_global.groupby("age_band")["weight_kg"].median().to_dict()

    # Pass 1: Compute per-centre raw metrics.
    raw_profiles: list[dict] = []
    for c_row in centres_df.to_dict(orient="records"):
        cid = c_row["id"]
        c_meas = (
            measurements_df[measurements_df["centre_id"] == cid].copy()
            if not measurements_df.empty
            else pd.DataFrame()
        )

        total_slots = int(len(c_meas))
        missing_count = int(c_meas["is_missing"].astype(bool).sum()) if total_slots > 0 else 0
        missing_pct = round((missing_count / total_slots) * 100.0, 2) if total_slots > 0 else 0.0

        non_missing = c_meas[~c_meas["is_missing"].astype(bool)].copy() if total_slots > 0 else pd.DataFrame()
        if non_missing.empty:
            invalid_count = 0
            plausible_df = pd.DataFrame()
        else:
            w = pd.to_numeric(non_missing["weight_kg"], errors="coerce")
            h = pd.to_numeric(non_missing["height_cm"], errors="coerce")
            plausible_mask = (
                w.notna()
                & h.notna()
                & (w >= cfg.min_valid_weight_kg)
                & (w <= cfg.max_valid_weight_kg)
                & (h >= cfg.min_valid_height_cm)
                & (h <= cfg.max_valid_height_cm)
            )
            invalid_count = int((~plausible_mask).sum())
            plausible_df = non_missing[plausible_mask].copy()

        recorded_count = int(len(non_missing))
        plausible_count = int(len(plausible_df))

        # 1. Rounding detection (exact .0/.5 and 0.1kg display precision).
        if plausible_count > 0:
            exact_rnd_mask = _is_half_kg_rounded(plausible_df["weight_kg"], precision_decimals=2)
            display01_rnd_mask = _is_half_kg_rounded(plausible_df["weight_kg"], precision_decimals=1)
            rounded_count = int(exact_rnd_mask.sum())
            rounding_pct = round((rounded_count / plausible_count) * 100.0, 2)
            display01_rounding_pct = round((int(display01_rnd_mask.sum()) / plausible_count) * 100.0, 2)
        else:
            rounded_count = 0
            rounding_pct = 0.0
            display01_rounding_pct = 0.0

        # 2. Repeated measurement detection (consecutive monthly visits for same child).
        comparable_pairs = 0
        repeated_count = 0
        non_rounded_repeated_count = 0
        if plausible_count >= 2:
            ordered = plausible_df.sort_values(["child_id", "visit_index"]).copy()
            ordered["prev_weight"] = ordered.groupby("child_id")["weight_kg"].shift(1)
            ordered["prev_visit"] = ordered.groupby("child_id")["visit_index"].shift(1)
            comp = ordered[ordered["prev_visit"] == ordered["visit_index"] - 1].copy()
            comparable_pairs = int(len(comp))
            if comparable_pairs > 0:
                rep_mask = np.abs(comp["weight_kg"] - comp["prev_weight"]) < 1e-6
                repeated_count = int(rep_mask.sum())
                rep_rows = comp[rep_mask]
                if not rep_rows.empty:
                    non_rnd_mask = ~_is_half_kg_rounded(rep_rows["weight_kg"], precision_decimals=2)
                    non_rounded_repeated_count = int(non_rnd_mask.sum())

        repeated_pct = round((repeated_count / comparable_pairs) * 100.0, 2) if comparable_pairs > 0 else 0.0
        non_rounded_repeated_pct = (
            round((non_rounded_repeated_count / comparable_pairs) * 100.0, 2) if comparable_pairs > 0 else 0.0
        )

        # 4. Abnormal distribution detection (weight SD overall & within comparable age groups).
        weight_std = _safe_float(plausible_df["weight_kg"].std(ddof=1)) if plausible_count >= 2 else None
        recent_std = None
        under2_std = None
        over2_std = None
        if plausible_count >= 2:
            recent_df = plausible_df[plausible_df["visit_index"] >= 3]
            if len(recent_df) >= 2:
                recent_std = _safe_float(recent_df["weight_kg"].std(ddof=1))
            u2 = plausible_df[plausible_df["age_months"] < 24]
            o2 = plausible_df[plausible_df["age_months"] >= 24]
            if len(u2) >= 5:
                under2_std = _safe_float(u2["weight_kg"].std(ddof=1))
            if len(o2) >= 5:
                over2_std = _safe_float(o2["weight_kg"].std(ddof=1))

        # 5a. Age-adjusted median weight shift for peer comparison.
        age_adjusted_shift = None
        if plausible_count > 0 and age_band_medians:
            bands = (plausible_df["age_months"].astype(int) // 6) * 6
            expected = bands.map(age_band_medians)
            residuals = (plausible_df["weight_kg"] - expected).dropna()
            if not residuals.empty:
                age_adjusted_shift = _safe_float(residuals.median(), digits=3)

        raw_profiles.append(
            {
                "centre_id": cid,
                "centre_code": c_row["centre_code"],
                "centre_name": c_row["centre_name"],
                "sector_name": c_row["sector_name"],
                "is_synthetic": bool(c_row.get("is_synthetic", True)),
                "data_source": c_row.get("data_source", "SYNTHETIC_POSHAN_DEMO"),
                "metrics": {
                    "total_measurement_slots": total_slots,
                    "recorded_count": recorded_count,
                    "plausible_count": plausible_count,
                    "missing_count": missing_count,
                    "missing_pct": missing_pct,
                    "invalid_or_negative_count": invalid_count,
                    "rounded_count": rounded_count,
                    "rounding_pct": rounding_pct,
                    "display_01_rounding_pct": display01_rounding_pct,
                    "comparable_pairs": comparable_pairs,
                    "repeated_count": repeated_count,
                    "repeated_pct": repeated_pct,
                    "non_rounded_repeated_count": non_rounded_repeated_count,
                    "non_rounded_repeated_pct": non_rounded_repeated_pct,
                    "weight_std_kg": weight_std,
                    "recent_weight_std_kg": recent_std,
                    "under_24m_weight_std_kg": under2_std,
                    "over_24m_weight_std_kg": over2_std,
                    "age_adjusted_weight_shift_kg": age_adjusted_shift,
                },
            }
        )

    # Pass 2: Compute peer benchmarks (median + MAD) across eligible centres.
    eligible = [p for p in raw_profiles if p["metrics"]["plausible_count"] >= cfg.min_records_for_scoring]
    peer_source = eligible if eligible else raw_profiles

    peer_benchmarks = {
        "eligible_centres_count": len(eligible),
        "rounding_pct": _compute_peer_reference([p["metrics"]["rounding_pct"] for p in peer_source]),
        "repeated_pct": _compute_peer_reference([p["metrics"]["repeated_pct"] for p in peer_source]),
        "missing_pct": _compute_peer_reference([p["metrics"]["missing_pct"] for p in peer_source]),
        "weight_std_kg": _compute_peer_reference(
            [p["metrics"]["weight_std_kg"] for p in peer_source if p["metrics"]["weight_std_kg"] is not None]
        ),
        "age_adjusted_weight_shift_kg": _compute_peer_reference(
            [
                p["metrics"]["age_adjusted_weight_shift_kg"]
                for p in peer_source
                if p["metrics"]["age_adjusted_weight_shift_kg"] is not None
            ]
        ),
    }

    # Pass 3: Apply explainable rule-based priority system & generate plain-English reasons.
    final_centres: list[dict] = []
    priority_counts = {
        PRIORITY_HIGH: 0,
        PRIORITY_REVIEW: 0,
        PRIORITY_ROUTINE: 0,
        PRIORITY_INSUFFICIENT: 0,
    }

    for profile in raw_profiles:
        m = profile["metrics"]
        peer_comp = {
            "rounding_modified_z": _modified_z(m["rounding_pct"], peer_benchmarks["rounding_pct"]),
            "repeated_modified_z": _modified_z(m["repeated_pct"], peer_benchmarks["repeated_pct"]),
            "missing_modified_z": _modified_z(m["missing_pct"], peer_benchmarks["missing_pct"]),
            "weight_std_modified_z": _modified_z(m["weight_std_kg"], peer_benchmarks["weight_std_kg"]),
            "weight_shift_modified_z": _modified_z(
                m["age_adjusted_weight_shift_kg"], peer_benchmarks["age_adjusted_weight_shift_kg"]
            ),
        }

        if m["plausible_count"] < cfg.min_records_for_scoring and m["invalid_or_negative_count"] == 0:
            priority = PRIORITY_INSUFFICIENT
            reasons = [
                f"Only {m['plausible_count']} valid recorded measurements available "
                f"(minimum {cfg.min_records_for_scoring} required for statistical profiling)."
            ]
            recommended_actions = [
                "Collect additional monthly measurements before automated quality screening."
            ]
            independent_warnings: list[str] = []
        else:
            reasons: list[str] = []
            recommended_actions: list[str] = []
            independent_warnings = []

            # Check 1: Rounding warning (threshold OR extreme peer outlier).
            rounding_threshold_hit = m["rounding_pct"] >= cfg.rounding_threshold_pct
            rounding_peer_hit = (
                peer_comp["rounding_modified_z"] is not None
                and peer_comp["rounding_modified_z"] >= cfg.peer_mad_z_threshold
                and m["rounding_pct"] >= cfg.peer_rounding_min_pct
            )
            rounding_flagged = rounding_threshold_hit or rounding_peer_hit
            if rounding_flagged:
                reasons.append(
                    f"{m['rounded_count']} of {m['plausible_count']} measurements end in .0 or .5 kg "
                    f"({m['rounding_pct']:.1f}%)."
                )
                recommended_actions.append(
                    "Provide supportive coaching on reading exact 0.1 kg scale decimals and verify a sample."
                )
                independent_warnings.append("rounding_preference")

            # Check 2: Repeated weight warning (threshold OR extreme peer outlier), avoiding double counting.
            rep_threshold_hit = (
                m["comparable_pairs"] >= cfg.min_comparable_pairs
                and m["repeated_pct"] >= cfg.repetition_threshold_pct
            )
            rep_peer_hit = (
                m["comparable_pairs"] >= cfg.min_comparable_pairs
                and peer_comp["repeated_modified_z"] is not None
                and peer_comp["repeated_modified_z"] >= cfg.peer_mad_z_threshold
                and m["repeated_pct"] >= cfg.peer_repetition_min_pct
            )
            rep_flagged = rep_threshold_hit or rep_peer_hit
            if rep_flagged:
                reasons.append(
                    f"{m['repeated_count']} of {m['comparable_pairs']} comparable weights are unchanged "
                    f"({m['repeated_pct']:.1f}%)."
                )
                # Avoid double counting when repetition is purely an artifact of 0.5 kg rounding.
                rounding_induced_only = rounding_flagged and m["non_rounded_repeated_pct"] < 10.0
                if rounding_induced_only:
                    reasons.append(
                        "Unchanged weights largely coincide with .0/.5 kg rounding (not counted as a separate warning)."
                    )
                else:
                    independent_warnings.append("repeated_weights")
                    recommended_actions.append(
                        "Schedule a targeted supervisory visit for independent remeasurement of repeated entries."
                    )

            # Check 3: Basic plausibility & high missingness.
            if m["invalid_or_negative_count"] > 0:
                reasons.append(
                    f"{m['invalid_or_negative_count']} of {m['total_measurement_slots']} entries are negative, "
                    "null, or outside basic physical bounds."
                )
                independent_warnings.append("invalid_entries")
                recommended_actions.append(
                    "Review invalid measurement entries and remeasure affected children without delaying care."
                )

            missing_threshold_hit = m["missing_pct"] >= cfg.missing_threshold_pct
            missing_peer_hit = (
                peer_comp["missing_modified_z"] is not None
                and peer_comp["missing_modified_z"] >= cfg.peer_mad_z_threshold
                and m["missing_pct"] >= cfg.peer_missing_min_pct
            )
            if missing_threshold_hit or missing_peer_hit:
                reasons.append(
                    f"{m['missing_count']} of {m['total_measurement_slots']} scheduled measurements are missing "
                    f"({m['missing_pct']:.1f}%)."
                )
                independent_warnings.append("missing_measurements")
                recommended_actions.append(
                    "Follow up on missed scheduled weighings, prioritising previously SAM/MAM children."
                )

            # Check 4: Abnormal distribution spread (narrow SD vs peers).
            peer_sd_med = peer_benchmarks["weight_std_kg"]["median"]
            spread_flagged = (
                m["plausible_count"] >= 20
                and m["weight_std_kg"] is not None
                and m["weight_std_kg"] < cfg.min_weight_std_kg
                and (
                    peer_comp["weight_std_modified_z"] is None
                    or peer_comp["weight_std_modified_z"] <= -2.5
                    or m["weight_std_kg"] < (peer_sd_med - 0.5)
                )
            )
            if spread_flagged:
                reasons.append(
                    f"Recorded weight spread is unusually narrow (SD {m['weight_std_kg']:.2f} kg "
                    f"vs peer median {peer_sd_med:.2f} kg)."
                )
                independent_warnings.append("narrow_distribution")
                recommended_actions.append(
                    "Check measurement workflow and weighing equipment for clustered or copied values."
                )

            # Check 5: Positive systematic peer weight shift (potential scale zero/calibration offset).
            shift = m["age_adjusted_weight_shift_kg"]
            shift_z = peer_comp["weight_shift_modified_z"]
            if (
                shift is not None
                and shift >= cfg.scale_shift_threshold_kg
                and (shift_z is None or shift_z >= 2.5)
            ):
                reasons.append(
                    f"Age-adjusted median weight is +{shift:.2f} kg above peers (possible weighing scale calibration offset)."
                )
                independent_warnings.append("scale_calibration_shift")
                recommended_actions.append(
                    "Verify weighing scale zeroing and test with a known calibration weight."
                )

            if len(independent_warnings) >= 2:
                priority = PRIORITY_HIGH
            elif len(independent_warnings) == 1:
                priority = PRIORITY_REVIEW
            else:
                priority = PRIORITY_ROUTINE
                reasons.append("All quality indicators are within routine peer ranges.")
                recommended_actions.append(
                    "Continue routine monthly monitoring and include in random baseline sampling."
                )

        priority_counts[priority] += 1
        final_centres.append(
            {
                **profile,
                "priority": priority,
                "independent_warning_count": len(independent_warnings),
                "warning_categories": independent_warnings,
                "peer_comparison": peer_comp,
                "reasons": reasons,
                "recommended_actions": list(dict.fromkeys(recommended_actions)),
            }
        )

    priority_rank = {
        PRIORITY_HIGH: 0,
        PRIORITY_REVIEW: 1,
        PRIORITY_INSUFFICIENT: 2,
        PRIORITY_ROUTINE: 3,
    }
    final_centres.sort(key=lambda item: (priority_rank[item["priority"]], -item["independent_warning_count"], item["centre_code"]))

    total_slots = sum(p["metrics"]["total_measurement_slots"] for p in final_centres)
    total_recorded = sum(p["metrics"]["recorded_count"] for p in final_centres)
    total_missing = sum(p["metrics"]["missing_count"] for p in final_centres)

    return {
        "centres": final_centres,
        "summary": {
            "total_centres": len(final_centres),
            "priority_counts": priority_counts,
            "total_measurement_slots": total_slots,
            "total_recorded_measurements": total_recorded,
            "total_missing_measurements": total_missing,
            "peer_benchmarks": peer_benchmarks,
            "thresholds_used": asdict(cfg),
            "note": "Illustrative statistical quality profiles on synthetic data; never punitive worker scores and never blocks urgent care.",
        },
    }
