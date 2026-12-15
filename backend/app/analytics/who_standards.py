"""WHO 2006 Child Growth Standards (0-60 months) LMS calculator and plausibility checks.

Uses verifiable WHO LMS reference tables stored in data/public/who_2006/.
Implements the WHO Box-Cox transformation with restricted |Z| > 3 tail
adjustment for weight-based indicators (WAZ, WFL/WFH) and standard
age-appropriate recumbent length (<24m) vs standing height (>=24m) handling.

Calculated Z-scores are non-diagnostic statistical indicators and never
overwrite clinical classifications or trigger automated diagnoses.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from app.config import PROJECT_ROOT

WHO_DATA_DIR = PROJECT_ROOT / "data" / "public" / "who_2006"

# Official WHO 2006 biological plausibility (flagging) limits
WHO_WAZ_MIN = -6.0
WHO_WAZ_MAX = 5.0
WHO_HAZ_MIN = -6.0
WHO_HAZ_MAX = 6.0
WHO_WHZ_MIN = -5.0
WHO_WHZ_MAX = 5.0


@lru_cache(maxsize=1)
def _load_who_tables() -> dict[tuple[str, str], tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    """Load and cache sorted WHO 2006 LMS arrays keyed by (table_key, sex)."""
    specs = {
        ("wfa", "M"): ("wfa_boys_0_5_zscores.json", "Month"),
        ("wfa", "F"): ("wfa_girls_0_5_zscores.json", "Month"),
        ("lhfa_0_2", "M"): ("lhfa_boys_0_2_zscores.json", "Month"),
        ("lhfa_0_2", "F"): ("lhfa_girls_0_2_zscores.json", "Month"),
        ("lhfa_2_5", "M"): ("lhfa_boys_2_5_zscores.json", "Month"),
        ("lhfa_2_5", "F"): ("lhfa_girls_2_5_zscores.json", "Month"),
        ("wfl", "M"): ("wfl_boys_0_2_zscores.json", "Length"),
        ("wfl", "F"): ("wfl_girls_0_2_zscores.json", "Length"),
        ("wfh", "M"): ("wfh_boys_2_5_zscores.json", "Height"),
        ("wfh", "F"): ("wfh_girls_2_5_zscores.json", "Height"),
    }
    loaded: dict[tuple[str, str], tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
    for key, (filename, x_col) in specs.items():
        path = WHO_DATA_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"WHO reference table missing: {path}")
        rows = json.loads(path.read_text(encoding="utf-8"))
        xs = np.array([float(r[x_col]) for r in rows], dtype=float)
        ls = np.array([float(r["L"]) for r in rows], dtype=float)
        ms = np.array([float(r["M"]) for r in rows], dtype=float)
        ss = np.array([float(r["S"]) for r in rows], dtype=float)
        order = np.argsort(xs)
        loaded[key] = (xs[order], ls[order], ms[order], ss[order])
    return loaded


def _lms_zscore(
    y: float,
    x: float,
    table: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    restrict_tails: bool = True,
) -> float | None:
    """Compute WHO LMS Z-score with linear interpolation and optional |Z|>3 tail restriction."""
    xs, ls, ms, ss = table
    if y is None or x is None or np.isnan(y) or np.isnan(x) or y <= 0.0:
        return None
    if x < xs[0] or x > xs[-1]:
        return None

    L = float(np.interp(x, xs, ls))
    M = float(np.interp(x, xs, ms))
    S = float(np.interp(x, xs, ss))
    if M <= 0.0 or S <= 0.0:
        return None

    z = (((y / M) ** L) - 1.0) / (L * S) if abs(L) > 1e-9 else (math.log(y / M) / S)

    if restrict_tails:
        def _sd_value(k: float) -> float:
            if abs(L) > 1e-9:
                inner = 1.0 + L * S * k
                if inner <= 0.0:
                    return M * math.exp(S * k)
                return M * (inner ** (1.0 / L))
            return M * math.exp(S * k)

        if z > 3.0:
            sd3 = _sd_value(3.0)
            sd2 = _sd_value(2.0)
            denom = sd3 - sd2
            if denom > 0.0:
                z = 3.0 + (y - sd3) / denom
        elif z < -3.0:
            sd3n = _sd_value(-3.0)
            sd2n = _sd_value(-2.0)
            denom = sd2n - sd3n
            if denom > 0.0:
                z = -3.0 + (y - sd3n) / denom

    return round(float(z), 2)


def adjust_length_height(age_months: float, height_cm: float, measure: str | None = None) -> tuple[float, str]:
    """Adjust recumbent length vs standing height per WHO 2006 Technical Report.

    - Children < 24 months should be measured recumbent (length). If measured standing ('h'), add 0.7 cm.
    - Children >= 24 months should be measured standing (height). If measured recumbent ('l'), subtract 0.7 cm.
    - When 'measure' is omitted/None, assumes age-appropriate standard position.
    """
    pos = (measure or "").strip().lower()
    if age_months < 24.0:
        if pos == "h":
            return round(height_cm + 0.7, 2), "adjusted_standing_to_length"
        return height_cm, "recumbent_length"
    if pos == "l":
        return round(height_cm - 0.7, 2), "adjusted_length_to_standing"
    return height_cm, "standing_height"


def compute_who_zscores(
    age_months: float | None,
    sex: str | None,
    weight_kg: float | None,
    height_cm: float | None,
    measure: str | None = None,
) -> dict:
    """Calculate WHO 2006 WAZ, HAZ, WHZ/WLZ and biological plausibility flags for one measurement."""
    issues: list[str] = []
    norm_sex = (sex or "").strip().upper()
    if norm_sex not in ("M", "F"):
        issues.append("invalid_sex")
        return {
            "waz": None,
            "haz": None,
            "whz": None,
            "whz_table": None,
            "adjusted_height_cm": None,
            "position_mode": None,
            "is_biologically_plausible": False,
            "plausibility_flags": issues,
        }

    if age_months is None or np.isnan(float(age_months)):
        issues.append("missing_age")
        return {
            "waz": None,
            "haz": None,
            "whz": None,
            "whz_table": None,
            "adjusted_height_cm": None,
            "position_mode": None,
            "is_biologically_plausible": False,
            "plausibility_flags": issues,
        }

    age = float(age_months)
    if age < 0.0 or age > 60.0:
        issues.append("age_out_of_who_range_0_60m")
        return {
            "waz": None,
            "haz": None,
            "whz": None,
            "whz_table": None,
            "adjusted_height_cm": None,
            "position_mode": None,
            "is_biologically_plausible": False,
            "plausibility_flags": issues,
        }

    tables = _load_who_tables()

    waz: float | None = None
    if weight_kg is not None and not np.isnan(float(weight_kg)) and float(weight_kg) > 0.0:
        waz = _lms_zscore(float(weight_kg), age, tables[("wfa", norm_sex)], restrict_tails=True)
    else:
        issues.append("missing_or_nonpositive_weight")

    haz: float | None = None
    whz: float | None = None
    whz_table: str | None = None
    adj_h: float | None = None
    pos_mode: str | None = None

    if height_cm is not None and not np.isnan(float(height_cm)) and float(height_cm) > 0.0:
        adj_h, pos_mode = adjust_length_height(age, float(height_cm), measure=measure)
        lhfa_key = ("lhfa_0_2", norm_sex) if age < 24.0 else ("lhfa_2_5", norm_sex)
        haz = _lms_zscore(adj_h, age, tables[lhfa_key], restrict_tails=False)

        if weight_kg is not None and not np.isnan(float(weight_kg)) and float(weight_kg) > 0.0:
            # Prefer age-matched table (WFL <24m: 45-110 cm; WFH >=24m: 65-120 cm), with range fallback.
            if age < 24.0:
                if 45.0 <= adj_h <= 110.0:
                    whz_table = "wfl_0_2"
                    whz = _lms_zscore(float(weight_kg), adj_h, tables[("wfl", norm_sex)], restrict_tails=True)
                elif 110.0 < adj_h <= 120.0:
                    whz_table = "wfh_2_5_fallback"
                    whz = _lms_zscore(float(weight_kg), adj_h, tables[("wfh", norm_sex)], restrict_tails=True)
                else:
                    issues.append("length_out_of_who_range")
            else:
                if 65.0 <= adj_h <= 120.0:
                    whz_table = "wfh_2_5"
                    whz = _lms_zscore(float(weight_kg), adj_h, tables[("wfh", norm_sex)], restrict_tails=True)
                elif 45.0 <= adj_h < 65.0:
                    whz_table = "wfl_0_2_fallback"
                    whz = _lms_zscore(float(weight_kg), adj_h, tables[("wfl", norm_sex)], restrict_tails=True)
                else:
                    issues.append("height_out_of_who_range")
    else:
        issues.append("missing_or_nonpositive_height")

    if waz is not None and (waz < WHO_WAZ_MIN or waz > WHO_WAZ_MAX):
        issues.append("waz_implausible")
    if haz is not None and (haz < WHO_HAZ_MIN or haz > WHO_HAZ_MAX):
        issues.append("haz_implausible")
    if whz is not None and (whz < WHO_WHZ_MIN or whz > WHO_WHZ_MAX):
        issues.append("whz_implausible")

    blocking_flags = {
        "invalid_sex",
        "missing_age",
        "age_out_of_who_range_0_60m",
        "missing_or_nonpositive_weight",
        "missing_or_nonpositive_height",
        "length_out_of_who_range",
        "height_out_of_who_range",
        "waz_implausible",
        "haz_implausible",
        "whz_implausible",
    }
    is_plausible = not any(flag in blocking_flags for flag in issues)

    return {
        "waz": waz,
        "haz": haz,
        "whz": whz,
        "whz_table": whz_table,
        "adjusted_height_cm": adj_h,
        "position_mode": pos_mode,
        "is_biologically_plausible": is_plausible,
        "plausibility_flags": issues,
    }


def enrich_measurements_with_who(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of measurements DataFrame enriched with who_waz, who_haz, who_whz, and plausibility columns.

    Expects columns: age_months, weight_kg, height_cm, is_missing, and sex (defaults to 'F' only if absent?
    No: requires explicit sex; rows with missing/invalid sex receive None Z-scores and 'invalid_sex').
    """
    out = df.copy()
    if out.empty:
        out["who_waz"] = pd.Series(dtype=float)
        out["who_haz"] = pd.Series(dtype=float)
        out["who_whz"] = pd.Series(dtype=float)
        out["who_plausible"] = pd.Series(dtype=bool)
        out["who_flags"] = pd.Series(dtype=object)
        return out

    waz_list: list[float | None] = []
    haz_list: list[float | None] = []
    whz_list: list[float | None] = []
    plaus_list: list[bool] = []
    flags_list: list[list[str]] = []

    has_sex = "sex" in out.columns
    has_measure = "measure" in out.columns

    for row in out.to_dict(orient="records"):
        if bool(row.get("is_missing", False)):
            waz_list.append(None)
            haz_list.append(None)
            whz_list.append(None)
            plaus_list.append(False)
            flags_list.append(["missing_measurement"])
            continue

        sex_val = row.get("sex") if has_sex else None
        measure_val = row.get("measure") if has_measure else None
        w_val = row.get("weight_kg")
        h_val = row.get("height_cm")
        a_val = row.get("age_months")
        res = compute_who_zscores(
            age_months=None if pd.isna(a_val) else float(a_val),
            sex=None if pd.isna(sex_val) else str(sex_val),
            weight_kg=None if pd.isna(w_val) else float(w_val),
            height_cm=None if pd.isna(h_val) else float(h_val),
            measure=None if (measure_val is None or pd.isna(measure_val)) else str(measure_val),
        )
        waz_list.append(res["waz"])
        haz_list.append(res["haz"])
        whz_list.append(res["whz"])
        plaus_list.append(res["is_biologically_plausible"])
        flags_list.append(res["plausibility_flags"])

    out["who_waz"] = waz_list
    out["who_haz"] = haz_list
    out["who_whz"] = whz_list
    out["who_plausible"] = plaus_list
    out["who_flags"] = flags_list
    return out
