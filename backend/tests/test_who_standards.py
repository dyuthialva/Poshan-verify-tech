"""Independent validation tests for WHO 2006 Child Growth Standards LMS implementation."""

import csv
import numpy as np

from app.analytics.who_standards import WHO_DATA_DIR, adjust_length_height, compute_who_zscores


def test_who_lms_validated_against_independent_who_anthro_survey():
    """Validate WAZ, HAZ, WHZ against WHO Anthro (igrowup) reference values in survey_z_rc.csv."""
    survey_path = WHO_DATA_DIR / "who_anthro_reference_survey.csv"
    assert survey_path.exists()

    waz_diffs, haz_diffs, whz_diffs = [], [], []
    with survey_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            age = float(row["agemons"])
            if age > 60.0:
                continue
            sex = "M" if row["GENDER"] == "1" else "F"
            weight = float(row["WEIGHT"]) if row["WEIGHT"] else None
            height = float(row["HEIGHT"]) if row["HEIGHT"] else None
            measure = (row.get("measure") or "").strip().lower() or None

            res = compute_who_zscores(age, sex, weight, height, measure=measure)

            if res["waz"] is not None and row["_ZWEI"]:
                waz_diffs.append(abs(res["waz"] - float(row["_ZWEI"])))
            if res["haz"] is not None and row["_ZLEN"]:
                haz_diffs.append(abs(res["haz"] - float(row["_ZLEN"])))
            if res["whz"] is not None and row["_ZWFL"]:
                whz_diffs.append(abs(res["whz"] - float(row["_ZWFL"])))

    assert len(waz_diffs) >= 480
    assert len(haz_diffs) >= 465
    assert len(whz_diffs) >= 455
    assert float(np.mean(waz_diffs)) < 0.02
    assert float(np.mean(haz_diffs)) < 0.02
    assert float(np.mean(whz_diffs)) < 0.01
    assert float(np.max(whz_diffs)) <= 0.05


def test_length_and_height_position_adjustment():
    # Standing height measured under 24 months adds +0.7 cm to convert to recumbent length
    adj_u24, mode_u24 = adjust_length_height(18.0, 80.0, measure="h")
    assert adj_u24 == 80.7
    assert mode_u24 == "adjusted_standing_to_length"

    # Recumbent length measured at >=24 months subtracts 0.7 cm to convert to standing height
    adj_o24, mode_o24 = adjust_length_height(30.0, 90.0, measure="l")
    assert adj_o24 == 89.3
    assert mode_o24 == "adjusted_length_to_standing"


def test_who_biological_plausibility_and_boundaries():
    # Extreme weight -> WAZ > +5 and WHZ > +5 implausible
    extreme = compute_who_zscores(24.0, "M", 28.0, 86.0)
    assert not extreme["is_biologically_plausible"]
    assert "waz_implausible" in extreme["plausibility_flags"]
    assert "whz_implausible" in extreme["plausibility_flags"]

    # Extreme height -> HAZ < -6 implausible
    stunted_err = compute_who_zscores(48.0, "F", 12.0, 62.0)
    assert not stunted_err["is_biologically_plausible"]
    assert "haz_implausible" in stunted_err["plausibility_flags"]

    # Age > 60 months -> out of WHO 0-60m reference range
    over_age = compute_who_zscores(65.0, "M", 18.0, 110.0)
    assert over_age["waz"] is None
    assert "age_out_of_who_range_0_60m" in over_age["plausibility_flags"]

    # Missing / invalid inputs handled safely
    missing = compute_who_zscores(24.0, "F", None, 85.0)
    assert missing["waz"] is None and missing["whz"] is None and missing["haz"] is not None
    assert "missing_or_nonpositive_weight" in missing["plausibility_flags"]
