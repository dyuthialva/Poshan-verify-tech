"""Layer 1 statistical verification engine (VERIFY).

Uses Python, Pandas, NumPy, SciPy, and verifiable WHO 2006 LMS standards to
compute explainable, non-punitive centre-level data quality profiles.
Never accesses hidden evaluation labels.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.stats import chisquare, median_abs_deviation

from app.analytics.who_standards import enrich_measurements_with_who

PRIORITY_ROUTINE = "Routine"
PRIORITY_REVIEW = "Review"
PRIORITY_HIGH = "High priority"
PRIORITY_INSUFFICIENT = "Insufficient data"

# Standard normal N(0,1) reference shares for WHO WHZ histogram bins
_WHZ_BIN_SPECS = [
    ("< -3", None, -3.0, 0.13),
    ("-3 to -2", -3.0, -2.0, 2.14),
    ("-2 to -1", -2.0, -1.0, 13.59),
    ("-1 to 0", -1.0, 0.0, 34.13),
    ("0 to +1", 0.0, 1.0, 34.13),
    ("+1 to +2", 1.0, 2.0, 13.59),
    ("> +2", 2.0, None, 2.28),
]


@dataclass(frozen=True)
class QualityThresholds:
    """Configurable thresholds for Layer 1 quality screening."""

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
    # Small-MAD safeguards preventing extreme Z-scores when peer rates cluster tightly
    min_mad_pct: float = 1.5
    min_mad_kg: float = 0.08
    # WHO 2006 anthropometric plausibility & WHZ dispersion cutoffs
    who_implausible_threshold_pct: float = 5.0
    min_whz_std: float = 0.65
    max_whz_std: float = 1.55
    # Basic physical sanity bounds (applied regardless of age/sex availability)
    min_valid_weight_kg: float = 1.0
    max_valid_weight_kg: float = 60.0
    min_valid_height_cm: float = 30.0
    max_valid_height_cm: float = 160.0


def _safe_float(val: object, digits: int = 2) -> float | None:
    if val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))):
        return None
    return round(float(val), digits)


def _compute_peer_reference(values: list[float], min_mad_floor: float = 0.0) -> dict[str, float | int]:
    """Compute robust peer median and MAD safely for small samples or zero MAD."""
    clean = [float(v) for v in values if v is not None and not np.isnan(v)]
    if not clean:
        return {"count": 0, "median": 0.0, "mad": 0.0, "stabilised_mad": 0.0}
    arr = np.asarray(clean, dtype=float)
    med = float(np.median(arr))
    mad = float(median_abs_deviation(arr, scale=1.0)) if len(arr) >= 2 else 0.0
    stabilised = max(mad, min_mad_floor) if mad > 1e-9 else 0.0
    return {
        "count": len(clean),
        "median": round(med, 3),
        "mad": round(mad, 3),
        "stabilised_mad": round(stabilised, 3),
    }


def _modified_z(
    value: float | None,
    peer_ref: dict[str, float | int],
    use_stabilised_mad: bool = True,
) -> float | None:
    """Compute robust modified Z-score handling small samples, zero MAD, and small-MAD floors."""
    if value is None or peer_ref["count"] < 3:
        return None
    raw_mad = float(peer_ref["mad"])
    if raw_mad <= 1e-9:
        return None
    denom = float(peer_ref.get("stabilised_mad", raw_mad)) if use_stabilised_mad else raw_mad
    if denom <= 1e-9:
        return None
    return round(0.6745 * (float(value) - float(peer_ref["median"])) / denom, 2)


def _is_half_kg_rounded(weights: pd.Series, precision_decimals: int = 2) -> pd.Series:
    """Check whether weights end in .0 or .5 kg at the given equipment precision."""
    rounded = np.round(weights.astype(float), precision_decimals)
    return np.abs(rounded * 2.0 - np.round(rounded * 2.0)) < 1e-6


def _estimate_device_precision(weights: pd.Series) -> dict:
    """Infer empirical weighing-scale precision from observed decimal digits."""
    if weights.empty:
        return {
            "estimated_step_kg": None,
            "two_decimal_pct": 0.0,
            "one_decimal_pct": 0.0,
            "half_kg_pct": 0.0,
            "note": "Insufficient measurements to infer scale precision.",
        }
    vals = weights.astype(float).to_numpy()
    cents = np.abs(np.round(vals * 100.0) % 10)
    non_zero_hundredths_pct = round(float(np.mean(cents > 0) * 100.0), 2)
    half_kg_pct = round(float(_is_half_kg_rounded(weights, precision_decimals=2).mean() * 100.0), 2)
    one_decimal_pct = round(100.0 - non_zero_hundredths_pct, 2)

    if half_kg_pct >= 85.0:
        step = 0.5
        note = "Readings cluster heavily on 0.5 kg increments (0.5 kg resolution or manual rounding)."
    elif non_zero_hundredths_pct < 5.0:
        step = 0.1
        note = "Observed readings align with 0.1 kg scale resolution (hundredths digit mostly zero)."
    else:
        step = 0.01
        note = "Observed readings use 0.01 kg digital precision (hundredths digits vary)."
    return {
        "estimated_step_kg": step,
        "two_decimal_pct": non_zero_hundredths_pct,
        "one_decimal_pct": one_decimal_pct,
        "half_kg_pct": half_kg_pct,
        "note": note,
    }


def _terminal_digit_profile(weights: pd.Series) -> tuple[list[dict], float | None, float | None]:
    """Compute tenths-digit (0-9) frequency histogram and chi-square uniformity test."""
    if weights.empty:
        hist = [{"digit": str(d), "count": 0, "observed_pct": 0.0, "expected_pct": 10.0} for d in range(10)]
        return hist, None, None
    tenths = (np.round(weights.astype(float) * 10.0).astype(int) % 10)
    counts = np.bincount(tenths, minlength=10)
    total = int(counts.sum())
    hist = [
        {
            "digit": str(d),
            "count": int(counts[d]),
            "observed_pct": round((int(counts[d]) / total) * 100.0, 2) if total > 0 else 0.0,
            "expected_pct": 10.0,
        }
        for d in range(10)
    ]
    chi2_val, p_val = (None, None)
    if total >= 20:
        stat, p = chisquare(counts)
        chi2_val = round(float(stat), 2)
        p_val = float(p)
    return hist, chi2_val, p_val


def _whz_distribution_profile(whz_series: pd.Series) -> dict:
    """Compute binned WHO WHZ histogram vs standard normal N(0,1) reference distribution."""
    clean = pd.to_numeric(whz_series, errors="coerce").dropna()
    valid_count = int(len(clean))
    bins_out: list[dict] = []
    for label, lo, hi, ref_pct in _WHZ_BIN_SPECS:
        if lo is None:
            cnt = int((clean < hi).sum())
        elif hi is None:
            cnt = int((clean >= lo).sum())
        else:
            cnt = int(((clean >= lo) & (clean < hi)).sum())
        bins_out.append(
            {
                "bin": label,
                "count": cnt,
                "observed_pct": round((cnt / valid_count) * 100.0, 2) if valid_count > 0 else 0.0,
                "who_reference_pct": ref_pct,
            }
        )
    return {
        "valid_whz_count": valid_count,
        "whz_mean": _safe_float(clean.mean()) if valid_count >= 1 else None,
        "whz_std": _safe_float(clean.std(ddof=1)) if valid_count >= 2 else None,
        "bins": bins_out,
    }


def evaluate_all_centres(
    centres_df: pd.DataFrame,
    measurements_df: pd.DataFrame,
    thresholds: QualityThresholds | None = None,
) -> dict:
    """Compute Layer 1 statistical metrics, WHO checks, peer comparisons, priorities, and visualisations."""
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
                "total_justified_exclusions": 0,
                "peer_benchmarks": {},
                "thresholds_used": asdict(cfg),
            },
        }

    # Enrich measurements with WHO 2006 WAZ/HAZ/WHZ when sex is provided
    has_sex = not measurements_df.empty and "sex" in measurements_df.columns and measurements_df["sex"].notna().any()
    if has_sex:
        meas_enriched = enrich_measurements_with_who(measurements_df)
    else:
        meas_enriched = measurements_df.copy()
        if not meas_enriched.empty:
            meas_enriched["who_waz"] = None
            meas_enriched["who_haz"] = None
            meas_enriched["who_whz"] = None
            meas_enriched["who_plausible"] = True
            meas_enriched["who_flags"] = [[] for _ in range(len(meas_enriched))]

    has_excluded_col = not meas_enriched.empty and "is_excluded" in meas_enriched.columns
    if not meas_enriched.empty and "visit_month" in meas_enriched.columns and meas_enriched["visit_month"].notna().any():
        months_sorted = sorted(str(v) for v in meas_enriched["visit_month"].dropna().unique())
        reporting_period = f"{months_sorted[0]} to {months_sorted[-1]}" if len(months_sorted) > 1 else months_sorted[0]
    else:
        reporting_period = "All available visits"

    # Precompute global 6-month age-band median weight for peer scale-shift comparison.
    age_band_medians: dict[int, float] = {}
    if not meas_enriched.empty:
        valid_mask = (
            (~meas_enriched["is_missing"].astype(bool))
            & meas_enriched["weight_kg"].notna()
            & (meas_enriched["weight_kg"] > 0)
        )
        valid_global = meas_enriched[valid_mask].copy()
        if not valid_global.empty:
            valid_global["age_band"] = (valid_global["age_months"].astype(int) // 6) * 6
            age_band_medians = valid_global.groupby("age_band")["weight_kg"].median().to_dict()

    # Pass 1: Compute per-centre raw metrics and visualisations.
    raw_profiles: list[dict] = []
    for c_row in centres_df.to_dict(orient="records"):
        cid = c_row["id"]
        c_meas = (
            meas_enriched[meas_enriched["centre_id"] == cid].copy()
            if not meas_enriched.empty
            else pd.DataFrame()
        )

        total_slots = int(len(c_meas))
        missing_mask = c_meas["is_missing"].astype(bool) if total_slots > 0 else pd.Series(dtype=bool)
        missing_count = int(missing_mask.sum()) if total_slots > 0 else 0
        excluded_missing_count = (
            int((missing_mask & c_meas["is_excluded"].astype(bool)).sum())
            if (total_slots > 0 and has_excluded_col)
            else 0
        )
        unresolved_missing_count = max(0, missing_count - excluded_missing_count)
        effective_slots = max(0, total_slots - excluded_missing_count)
        missing_pct = round((unresolved_missing_count / effective_slots) * 100.0, 2) if effective_slots > 0 else 0.0
        raw_missing_pct = round((missing_count / total_slots) * 100.0, 2) if total_slots > 0 else 0.0

        non_missing = c_meas[~missing_mask].copy() if total_slots > 0 else pd.DataFrame()
        if non_missing.empty:
            invalid_count = 0
            who_implausible_count = 0
            height_shrinkage_count = 0
            plausible_df = pd.DataFrame()
        else:
            w = pd.to_numeric(non_missing["weight_kg"], errors="coerce")
            h = pd.to_numeric(non_missing["height_cm"], errors="coerce")
            physical_mask = (
                w.notna()
                & h.notna()
                & (w >= cfg.min_valid_weight_kg)
                & (w <= cfg.max_valid_weight_kg)
                & (h >= cfg.min_valid_height_cm)
                & (h <= cfg.max_valid_height_cm)
            )
            invalid_count = int((~physical_mask).sum())
            plausible_df = non_missing[physical_mask].copy()
            who_implausible_count = (
                int((~plausible_df["who_plausible"].astype(bool)).sum())
                if (has_sex and not plausible_df.empty)
                else 0
            )
            # Longitudinal impossible height shrinkage (> 0.5 cm loss between adjacent visits)
            height_shrinkage_count = 0
            if len(plausible_df) >= 2:
                h_ord = plausible_df.sort_values(["child_id", "visit_index"]).copy()
                h_ord["prev_h"] = h_ord.groupby("child_id")["height_cm"].shift(1)
                h_ord["prev_v"] = h_ord.groupby("child_id")["visit_index"].shift(1)
                adj_h = h_ord[h_ord["prev_v"] == h_ord["visit_index"] - 1]
                if not adj_h.empty:
                    height_shrinkage_count = int((adj_h["height_cm"] < (adj_h["prev_h"] - 0.5)).sum())

        recorded_count = int(len(non_missing))
        plausible_count = int(len(plausible_df))
        who_implausible_pct = round((who_implausible_count / plausible_count) * 100.0, 2) if plausible_count > 0 else 0.0

        # 1. Rounding & full 0-9 terminal-digit preference
        if plausible_count > 0:
            exact_rnd_mask = _is_half_kg_rounded(plausible_df["weight_kg"], precision_decimals=2)
            display01_rnd_mask = _is_half_kg_rounded(plausible_df["weight_kg"], precision_decimals=1)
            rounded_count = int(exact_rnd_mask.sum())
            rounding_pct = round((rounded_count / plausible_count) * 100.0, 2)
            display01_rounding_pct = round((int(display01_rnd_mask.sum()) / plausible_count) * 100.0, 2)
            digit_hist, digit_chi2, digit_p = _terminal_digit_profile(plausible_df["weight_kg"])
            device_precision = _estimate_device_precision(plausible_df["weight_kg"])
        else:
            rounded_count = 0
            rounding_pct = 0.0
            display01_rounding_pct = 0.0
            digit_hist, digit_chi2, digit_p = _terminal_digit_profile(pd.Series(dtype=float))
            device_precision = _estimate_device_precision(pd.Series(dtype=float))

        # 2. Repeated measurement detection (consecutive monthly visits for same child)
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

        # 4. Distribution analysis (raw weight SD + WHO WHZ SD)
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

        if has_sex and not plausible_df.empty:
            who_valid_whz = plausible_df.loc[plausible_df["who_plausible"].astype(bool), "who_whz"]
            whz_profile = _whz_distribution_profile(who_valid_whz)
        else:
            whz_profile = _whz_distribution_profile(pd.Series(dtype=float))

        # 1-kg weight histogram directly from centre records
        if plausible_count > 0:
            bins_1kg = plausible_df["weight_kg"].astype(int).value_counts().sort_index()
            weight_hist = [{"kg": int(k), "count": int(v)} for k, v in bins_1kg.items()]
        else:
            weight_hist = []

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
                "reporting_period": reporting_period,
                "metrics": {
                    "total_measurement_slots": total_slots,
                    "effective_measurement_slots": effective_slots,
                    "excluded_missing_count": excluded_missing_count,
                    "recorded_count": recorded_count,
                    "plausible_count": plausible_count,
                    "missing_count": unresolved_missing_count,
                    "raw_missing_count": missing_count,
                    "missing_pct": missing_pct,
                    "raw_missing_pct": raw_missing_pct,
                    "invalid_or_negative_count": invalid_count,
                    "who_implausible_count": who_implausible_count,
                    "who_implausible_pct": who_implausible_pct,
                    "height_shrinkage_count": height_shrinkage_count,
                    "rounded_count": rounded_count,
                    "rounding_pct": rounding_pct,
                    "display_01_rounding_pct": display01_rounding_pct,
                    "terminal_digit_chi2": digit_chi2,
                    "terminal_digit_p_value": round(digit_p, 6) if digit_p is not None else None,
                    "comparable_pairs": comparable_pairs,
                    "repeated_count": repeated_count,
                    "repeated_pct": repeated_pct,
                    "non_rounded_repeated_count": non_rounded_repeated_count,
                    "non_rounded_repeated_pct": non_rounded_repeated_pct,
                    "weight_std_kg": weight_std,
                    "recent_weight_std_kg": recent_std,
                    "under_24m_weight_std_kg": under2_std,
                    "over_24m_weight_std_kg": over2_std,
                    "whz_mean": whz_profile["whz_mean"],
                    "whz_std": whz_profile["whz_std"],
                    "valid_whz_count": whz_profile["valid_whz_count"],
                    "age_adjusted_weight_shift_kg": age_adjusted_shift,
                },
                "visualisations": {
                    "terminal_digit_histogram": digit_hist,
                    "device_precision": device_precision,
                    "whz_distribution": whz_profile,
                    "weight_distribution": weight_hist,
                },
            }
        )

    # Pass 2: Compute peer benchmarks (median + MAD + stabilised MAD) across eligible centres.
    eligible = [p for p in raw_profiles if p["metrics"]["plausible_count"] >= cfg.min_records_for_scoring]
    peer_source = eligible if eligible else raw_profiles

    peer_benchmarks = {
        "eligible_centres_count": len(eligible),
        "rounding_pct": _compute_peer_reference(
            [p["metrics"]["rounding_pct"] for p in peer_source], min_mad_floor=cfg.min_mad_pct
        ),
        "repeated_pct": _compute_peer_reference(
            [p["metrics"]["repeated_pct"] for p in peer_source], min_mad_floor=cfg.min_mad_pct
        ),
        "missing_pct": _compute_peer_reference(
            [p["metrics"]["missing_pct"] for p in peer_source], min_mad_floor=cfg.min_mad_pct
        ),
        "weight_std_kg": _compute_peer_reference(
            [p["metrics"]["weight_std_kg"] for p in peer_source if p["metrics"]["weight_std_kg"] is not None],
            min_mad_floor=cfg.min_mad_kg,
        ),
        "whz_std": _compute_peer_reference(
            [p["metrics"]["whz_std"] for p in peer_source if p["metrics"]["whz_std"] is not None],
            min_mad_floor=cfg.min_mad_kg,
        ),
        "age_adjusted_weight_shift_kg": _compute_peer_reference(
            [
                p["metrics"]["age_adjusted_weight_shift_kg"]
                for p in peer_source
                if p["metrics"]["age_adjusted_weight_shift_kg"] is not None
            ],
            min_mad_floor=cfg.min_mad_kg,
        ),
    }

    # Pass 3: Apply explainable rule-based priority system & generate structured indicator metadata.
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
            "rounding_modified_z": _modified_z(m["rounding_pct"], peer_benchmarks["rounding_pct"], True),
            "repeated_modified_z": _modified_z(m["repeated_pct"], peer_benchmarks["repeated_pct"], True),
            "missing_modified_z": _modified_z(m["missing_pct"], peer_benchmarks["missing_pct"], True),
            "weight_std_modified_z": _modified_z(m["weight_std_kg"], peer_benchmarks["weight_std_kg"], True),
            "whz_std_modified_z": _modified_z(m["whz_std"], peer_benchmarks["whz_std"], True),
            "weight_shift_modified_z": _modified_z(
                m["age_adjusted_weight_shift_kg"], peer_benchmarks["age_adjusted_weight_shift_kg"], True
            ),
            "raw_rounding_modified_z": _modified_z(m["rounding_pct"], peer_benchmarks["rounding_pct"], False),
            "raw_repeated_modified_z": _modified_z(m["repeated_pct"], peer_benchmarks["repeated_pct"], False),
            "raw_missing_modified_z": _modified_z(m["missing_pct"], peer_benchmarks["missing_pct"], False),
            "mad_safeguard": (
                f"Small-MAD floor ({cfg.min_mad_pct}% for rates, {cfg.min_mad_kg} for kg/SD) applied when MAD > 0; "
                "returns unavailable when peer count < 3 or MAD = 0."
            ),
        }

        indicators: list[dict] = []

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
            reasons = []
            recommended_actions = []
            independent_warnings = []

            # Check 1: Rounding & terminal-digit preference (adjusts peer floor when scale step is 0.1 kg)
            is_coarse_01 = profile["visualisations"]["device_precision"]["estimated_step_kg"] == 0.1
            rounding_threshold_hit = m["rounding_pct"] >= cfg.rounding_threshold_pct
            if is_coarse_01:
                # At 0.1 kg precision, .0/.5 naturally occurs ~20% of the time; require chi-square digit skew or >=40%
                rounding_peer_hit = (
                    m["terminal_digit_p_value"] is not None
                    and m["terminal_digit_p_value"] < 0.001
                    and m["rounding_pct"] >= 30.0
                )
            else:
                rounding_peer_hit = (
                    peer_comp["rounding_modified_z"] is not None
                    and peer_comp["rounding_modified_z"] >= cfg.peer_mad_z_threshold
                    and m["rounding_pct"] >= cfg.peer_rounding_min_pct
                )
            rounding_flagged = rounding_threshold_hit or rounding_peer_hit
            rnd_action = "Provide supportive coaching on reading exact 0.1 kg scale decimals and verify a sample."
            rnd_expl = (
                f"{m['rounded_count']} of {m['plausible_count']} measurements end in .0 or .5 kg "
                f"({m['rounding_pct']:.1f}%)."
            )
            if m["terminal_digit_chi2"] is not None:
                rnd_expl += f" Tenths-digit chi-square = {m['terminal_digit_chi2']} (p = {m['terminal_digit_p_value']})."
            if rounding_flagged:
                reasons.append(rnd_expl)
                recommended_actions.append(rnd_action)
                independent_warnings.append("rounding_preference")
            indicators.append(
                {
                    "key": "rounding_preference",
                    "label": "Terminal-digit preference & rounding",
                    "value": m["rounding_pct"],
                    "unit": "%",
                    "numerator": m["rounded_count"],
                    "denominator": m["plausible_count"],
                    "reporting_period": reporting_period,
                    "threshold": f">={cfg.rounding_threshold_pct}% or (Z>={cfg.peer_mad_z_threshold} & >={cfg.peer_rounding_min_pct}%)",
                    "flagged": rounding_flagged,
                    "counts_as_independent_warning": rounding_flagged,
                    "peer_median": peer_benchmarks["rounding_pct"]["median"],
                    "peer_mad": peer_benchmarks["rounding_pct"]["mad"],
                    "modified_z": peer_comp["rounding_modified_z"],
                    "raw_modified_z": peer_comp["raw_rounding_modified_z"],
                    "explanation": rnd_expl if rounding_flagged else "Terminal-digit .0/.5 frequency is within routine peer range.",
                    "recommended_action": rnd_action if rounding_flagged else "Continue routine recording.",
                    "limitations": "Half-kg heaping assumes 0.01 kg scale precision; coarse 0.1 kg scales naturally yield ~20% .0/.5 endings.",
                }
            )

            # Check 2: Repeated longitudinal measurements (with anti-double-counting)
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
            rep_counts = False
            rep_action = "Schedule a targeted supervisory visit for independent remeasurement of repeated entries."
            rep_expl = (
                f"{m['repeated_count']} of {m['comparable_pairs']} comparable weights are unchanged "
                f"({m['repeated_pct']:.1f}%)."
            )
            if rep_flagged:
                reasons.append(rep_expl)
                rounding_induced_only = rounding_flagged and m["non_rounded_repeated_pct"] < 10.0
                if rounding_induced_only:
                    reasons.append(
                        "Unchanged weights largely coincide with .0/.5 kg rounding (not counted as a separate warning)."
                    )
                else:
                    rep_counts = True
                    independent_warnings.append("repeated_weights")
                    recommended_actions.append(rep_action)
            indicators.append(
                {
                    "key": "repeated_weights",
                    "label": "Repeated longitudinal measurements",
                    "value": m["repeated_pct"],
                    "unit": "%",
                    "numerator": m["repeated_count"],
                    "denominator": m["comparable_pairs"],
                    "reporting_period": reporting_period,
                    "threshold": f">={cfg.repetition_threshold_pct}% or (Z>={cfg.peer_mad_z_threshold} & >={cfg.peer_repetition_min_pct}%), min {cfg.min_comparable_pairs} pairs",
                    "flagged": rep_flagged,
                    "counts_as_independent_warning": rep_counts,
                    "peer_median": peer_benchmarks["repeated_pct"]["median"],
                    "peer_mad": peer_benchmarks["repeated_pct"]["mad"],
                    "modified_z": peer_comp["repeated_modified_z"],
                    "raw_modified_z": peer_comp["raw_repeated_modified_z"],
                    "explanation": rep_expl if rep_flagged else "Adjacent monthly weights show expected variation.",
                    "recommended_action": rep_action if rep_counts else "Monitor during routine reviews.",
                    "limitations": "Missing months break adjacent pairs; older children on coarse 0.1 kg scales may legitimately have zero change over 1 month.",
                }
            )

            # Check 3: Anthropometric plausibility (physical bounds + WHO 2006 WAZ/HAZ/WHZ limits)
            phys_flag = m["invalid_or_negative_count"] > 0
            who_flag = has_sex and m["plausible_count"] >= 20 and m["who_implausible_pct"] >= cfg.who_implausible_threshold_pct
            plaus_flagged = phys_flag or who_flag
            plaus_parts = []
            if phys_flag:
                plaus_parts.append(
                    f"{m['invalid_or_negative_count']} of {m['total_measurement_slots']} entries are negative, null, or outside physical bounds."
                )
            if who_flag:
                plaus_parts.append(
                    f"{m['who_implausible_count']} of {m['plausible_count']} records ({m['who_implausible_pct']:.1f}%) exceed WHO 2006 biological Z-score bounds."
                )
            plaus_expl = " ".join(plaus_parts) if plaus_parts else (
                f"{m['who_implausible_count']} of {m['plausible_count']} records exceed WHO Z-score bounds ({m['who_implausible_pct']:.1f}%, within {cfg.who_implausible_threshold_pct:.1f}% tolerance)."
            )
            plaus_action = "Review invalid or extreme WHO-flagged measurement entries and remeasure affected children without delaying care."
            if plaus_flagged:
                reasons.append(plaus_expl)
                independent_warnings.append("invalid_entries")
                recommended_actions.append(plaus_action)
            indicators.append(
                {
                    "key": "anthropometric_plausibility",
                    "label": "WHO & physical plausibility",
                    "value": m["who_implausible_pct"] if has_sex else float(m["invalid_or_negative_count"]),
                    "unit": "%" if has_sex else "count",
                    "numerator": m["invalid_or_negative_count"] + m["who_implausible_count"],
                    "denominator": m["total_measurement_slots"] if phys_flag else m["plausible_count"],
                    "reporting_period": reporting_period,
                    "threshold": f"Physical invalid > 0 or WHO extreme Z >= {cfg.who_implausible_threshold_pct}%",
                    "flagged": plaus_flagged,
                    "counts_as_independent_warning": plaus_flagged,
                    "peer_median": None,
                    "peer_mad": None,
                    "modified_z": None,
                    "raw_modified_z": None,
                    "explanation": plaus_expl,
                    "recommended_action": plaus_action if plaus_flagged else "No biological plausibility action needed.",
                    "limitations": "WHO Z-scores use integer age_months and age-appropriate recumbent/standing defaults when posture is not recorded.",
                }
            )

            # Check 4: Distribution analysis (prefer age/height-standardised WHO WHZ SD when valid, fallback to raw weight SD)
            peer_sd_med = peer_benchmarks["weight_std_kg"]["median"]
            if has_sex and m["valid_whz_count"] >= 20 and m["whz_std"] is not None:
                spread_flagged = m["whz_std"] < cfg.min_whz_std or m["whz_std"] > cfg.max_whz_std
            else:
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
            spread_expl = (
                f"Weight SD = {m['weight_std_kg']} kg (peer median {peer_sd_med:.2f} kg)"
                + (f"; WHO WHZ SD = {m['whz_std']} (reference ~1.0)." if m["whz_std"] is not None else ".")
            )
            spread_action = "Check measurement workflow and weighing equipment for clustered or copied values."
            if spread_flagged:
                reasons.append(f"Abnormal measurement dispersion detected ({spread_expl})")
                independent_warnings.append("narrow_distribution")
                recommended_actions.append(spread_action)
            indicators.append(
                {
                    "key": "distribution_analysis",
                    "label": "Weight & WHO WHZ dispersion",
                    "value": m["whz_std"] if m["whz_std"] is not None else m["weight_std_kg"],
                    "unit": "WHZ SD" if m["whz_std"] is not None else "kg SD",
                    "numerator": None,
                    "denominator": m["valid_whz_count"] if m["whz_std"] is not None else m["plausible_count"],
                    "reporting_period": reporting_period,
                    "threshold": f"Weight SD < {cfg.min_weight_std_kg} kg or WHZ SD outside [{cfg.min_whz_std}, {cfg.max_whz_std}]",
                    "flagged": spread_flagged,
                    "counts_as_independent_warning": spread_flagged,
                    "peer_median": peer_benchmarks["whz_std"]["median"] if m["whz_std"] is not None else peer_sd_med,
                    "peer_mad": peer_benchmarks["whz_std"]["mad"] if m["whz_std"] is not None else peer_benchmarks["weight_std_kg"]["mad"],
                    "modified_z": peer_comp["whz_std_modified_z"] if m["whz_std"] is not None else peer_comp["weight_std_modified_z"],
                    "raw_modified_z": None,
                    "explanation": spread_expl if spread_flagged else "Weight and WHZ dispersion lie within expected population spread.",
                    "recommended_action": spread_action if spread_flagged else "Continue routine monitoring.",
                    "limitations": "Raw weight SD depends on age mix; WHZ SD adjusts for height/age and requires >=20 valid records.",
                }
            )

            # Check 5: Peer calibration shift (age-adjusted median residual)
            shift = m["age_adjusted_weight_shift_kg"]
            shift_z = peer_comp["weight_shift_modified_z"]
            shift_flagged = (
                shift is not None
                and shift >= cfg.scale_shift_threshold_kg
                and (shift_z is None or shift_z >= 2.5)
            )
            shift_expl = (
                f"Age-adjusted median weight is +{shift:.2f} kg above peers (possible weighing scale calibration offset)."
                if shift is not None and shift >= 0
                else f"Age-adjusted median weight is {shift if shift is not None else 0:.2f} kg relative to peers."
            )
            shift_action = "Verify weighing scale zeroing and test with a known calibration weight."
            if shift_flagged:
                reasons.append(shift_expl)
                independent_warnings.append("scale_calibration_shift")
                recommended_actions.append(shift_action)
            indicators.append(
                {
                    "key": "peer_comparison",
                    "label": "Peer age-adjusted calibration shift",
                    "value": shift,
                    "unit": "kg",
                    "numerator": None,
                    "denominator": m["plausible_count"],
                    "reporting_period": reporting_period,
                    "threshold": f">= +{cfg.scale_shift_threshold_kg} kg & peer Z >= 2.5",
                    "flagged": shift_flagged,
                    "counts_as_independent_warning": shift_flagged,
                    "peer_median": peer_benchmarks["age_adjusted_weight_shift_kg"]["median"],
                    "peer_mad": peer_benchmarks["age_adjusted_weight_shift_kg"]["mad"],
                    "modified_z": shift_z,
                    "raw_modified_z": None,
                    "explanation": shift_expl,
                    "recommended_action": shift_action if shift_flagged else "No positive scale offset detected.",
                    "limitations": "One-sided positive check avoids penalising genuinely undernourished populations, so negative scale offsets and mixed-malnutrition centres require random calibration visits.",
                }
            )

            # Check 6 (Additional): Unresolved missingness (excluding justified source exceptions)
            missing_threshold_hit = m["missing_pct"] >= cfg.missing_threshold_pct
            missing_peer_hit = (
                peer_comp["missing_modified_z"] is not None
                and peer_comp["missing_modified_z"] >= cfg.peer_mad_z_threshold
                and m["missing_pct"] >= cfg.peer_missing_min_pct
            )
            missing_flagged = missing_threshold_hit or missing_peer_hit
            miss_expl = (
                f"{m['missing_count']} of {m['effective_measurement_slots']} unresolved scheduled measurements are missing "
                f"({m['missing_pct']:.1f}%)"
                + (f" (excluding {m['excluded_missing_count']} documented exceptions)." if m["excluded_missing_count"] else ".")
            )
            miss_action = "Follow up on missed scheduled weighings, prioritising previously SAM/MAM children."
            if missing_flagged:
                reasons.append(miss_expl)
                independent_warnings.append("missing_measurements")
                recommended_actions.append(miss_action)
            indicators.append(
                {
                    "key": "missing_measurements",
                    "label": "Unresolved missed measurements",
                    "value": m["missing_pct"],
                    "unit": "%",
                    "numerator": m["missing_count"],
                    "denominator": m["effective_measurement_slots"],
                    "reporting_period": reporting_period,
                    "threshold": f">={cfg.missing_threshold_pct}% or (Z>={cfg.peer_mad_z_threshold} & >={cfg.peer_missing_min_pct}%)",
                    "flagged": missing_flagged,
                    "counts_as_independent_warning": missing_flagged,
                    "peer_median": peer_benchmarks["missing_pct"]["median"],
                    "peer_mad": peer_benchmarks["missing_pct"]["mad"],
                    "modified_z": peer_comp["missing_modified_z"],
                    "raw_modified_z": peer_comp["raw_missing_modified_z"],
                    "explanation": miss_expl if missing_flagged else "Unresolved missed measurement rate is within routine peer bounds.",
                    "recommended_action": miss_action if missing_flagged else "Maintain routine outreach.",
                    "limitations": "Documented exclusions (migration/transfer/refusal) are subtracted from the unresolved denominator while remaining auditable.",
                }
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
                "indicators": indicators,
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
    total_missing = sum(p["metrics"]["raw_missing_count"] for p in final_centres)
    total_excluded = sum(p["metrics"]["excluded_missing_count"] for p in final_centres)

    return {
        "centres": final_centres,
        "summary": {
            "total_centres": len(final_centres),
            "priority_counts": priority_counts,
            "total_measurement_slots": total_slots,
            "total_recorded_measurements": total_recorded,
            "total_missing_measurements": total_missing,
            "total_justified_exclusions": total_excluded,
            "reporting_period": reporting_period,
            "peer_benchmarks": peer_benchmarks,
            "thresholds_used": asdict(cfg),
            "note": "Illustrative statistical quality profiles on synthetic data with WHO 2006 reference indicators; never punitive worker scores and never blocks urgent care.",
        },
    }
