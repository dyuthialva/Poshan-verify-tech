"""Synchronisation service importing records through the tracker client boundary."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.extensions import db
from app.models.workflow import CaseEvent
from app.integrations.tracker_client import BasePoshanTrackerClient, get_tracker_client
from app.models import AnganwadiCentre, Child, FollowUpCase, Measurement, Referral, SyncRun


def _is_non_empty_str(value: object) -> bool:
    return isinstance(value, str) and len(value.strip()) > 0


def _parse_iso_date(value: object) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _validate_centre(row: dict) -> str | None:
    if not _is_non_empty_str(row.get("centre_code")):
        return "Missing centre_code"
    if not _is_non_empty_str(row.get("centre_name")):
        return "Missing centre_name"
    if not _is_non_empty_str(row.get("sector_name")):
        return "Missing sector_name"
    return None


def _validate_child(row: dict, valid_centres: set[str]) -> str | None:
    if not _is_non_empty_str(row.get("child_code")):
        return "Missing child_code"
    centre_code = row.get("centre_code")
    if not _is_non_empty_str(centre_code) or centre_code not in valid_centres:
        return f"Unknown or missing centre_code '{centre_code}'"
    if not _is_non_empty_str(row.get("full_name")):
        return "Missing full_name"
    if row.get("sex") not in ("M", "F"):
        return f"Invalid sex '{row.get('sex')}'"
    age = row.get("age_months_at_baseline")
    if not isinstance(age, (int, float)) or int(age) < 0:
        return f"Invalid age_months_at_baseline '{age}'"
    if row.get("baseline_nutrition_status") not in ("NORMAL", "MAM", "SAM"):
        return f"Invalid baseline_nutrition_status '{row.get('baseline_nutrition_status')}'"
    return None


def _validate_measurement(row: dict, valid_children: set[str], valid_centres: set[str]) -> str | None:
    if not _is_non_empty_str(row.get("measurement_code")):
        return "Missing measurement_code"
    child_code = row.get("child_code")
    centre_code = row.get("centre_code")
    if not _is_non_empty_str(child_code) or child_code not in valid_children:
        return f"Unknown or missing child_code '{child_code}'"
    if not _is_non_empty_str(centre_code) or centre_code not in valid_centres:
        return f"Unknown or missing centre_code '{centre_code}'"
    if not _is_non_empty_str(row.get("visit_month")):
        return "Missing visit_month"
    visit_index = row.get("visit_index")
    if not isinstance(visit_index, (int, float)) or int(visit_index) < 1:
        return f"Invalid visit_index '{visit_index}'"
    if _parse_iso_date(row.get("scheduled_date")) is None:
        return f"Invalid scheduled_date '{row.get('scheduled_date')}'"

    is_missing = bool(row.get("is_missing", False))
    if not is_missing:
        if _parse_iso_date(row.get("measurement_date")) is None:
            return f"Invalid measurement_date '{row.get('measurement_date')}'"
        weight = row.get("weight_kg")
        height = row.get("height_cm")
        if not isinstance(weight, (int, float)) or float(weight) <= 0:
            return f"Invalid weight_kg '{weight}'"
        if not isinstance(height, (int, float)) or float(height) <= 0:
            return f"Invalid height_cm '{height}'"
    return None


def _validate_referral(row: dict, valid_children: set[str]) -> str | None:
    if not _is_non_empty_str(row.get("referral_code")):
        return "Missing referral_code"
    child_code = row.get("child_code")
    if not _is_non_empty_str(child_code) or child_code not in valid_children:
        return f"Unknown or missing child_code '{child_code}'"
    if row.get("facility_type") not in ("NRC", "PHC", "CHC"):
        return f"Invalid facility_type '{row.get('facility_type')}'"
    if not _is_non_empty_str(row.get("facility_name")):
        return "Missing facility_name"
    if not _is_non_empty_str(row.get("reason")):
        return "Missing reason"
    if _parse_iso_date(row.get("referred_date")) is None:
        return f"Invalid referred_date '{row.get('referred_date')}'"
    return None


def sync_from_tracker(tracker_client: BasePoshanTrackerClient | None = None) -> dict:
    """Import synthetic records from the tracker client with deduplication & validation."""
    client = tracker_client or get_tracker_client()
    started_at = datetime.now(timezone.utc)

    raw_centres = client.fetch_centres()
    raw_children = client.fetch_children()
    raw_measurements = client.fetch_measurements()
    raw_referrals = client.fetch_referrals()

    validation_errors: list[dict] = []
    skipped_count = 0

    # 1. Centres
    existing_centres = {c.centre_code: c.id for c in AnganwadiCentre.query.all()}
    seen_centres = set(existing_centres.keys())
    new_centres: list[AnganwadiCentre] = []

    for row in raw_centres:
        err = _validate_centre(row)
        if err:
            validation_errors.append({"resource": "centres", "id": row.get("centre_code"), "error": err})
            continue
        code = row["centre_code"].strip()
        if code in seen_centres:
            skipped_count += 1
            continue
        seen_centres.add(code)
        new_centres.append(
            AnganwadiCentre(
                centre_code=code,
                centre_name=row["centre_name"].strip(),
                sector_name=row["sector_name"].strip(),
                block_name=(row.get("block_name") or "Pragati Demo Block").strip(),
                target_children_count=int(row.get("target_children_count") or 60),
                is_synthetic=bool(row.get("is_synthetic", True)),
                data_source=row.get("data_source") or "SYNTHETIC_POSHAN_DEMO",
            )
        )

    if new_centres:
        db.session.add_all(new_centres)
        db.session.flush()
        for c in new_centres:
            existing_centres[c.centre_code] = c.id

    # 2. Children
    existing_children = {ch.child_code: ch for ch in Child.query.all()}
    seen_children = set(existing_children.keys())
    new_children: list[Child] = []

    for row in raw_children:
        err = _validate_child(row, set(existing_centres.keys()))
        if err:
            validation_errors.append({"resource": "children", "id": row.get("child_code"), "error": err})
            continue
        code = row["child_code"].strip()
        if code in seen_children:
            skipped_count += 1
            continue
        seen_children.add(code)
        new_children.append(
            Child(
                child_code=code,
                centre_id=existing_centres[row["centre_code"].strip()],
                full_name=row["full_name"].strip(),
                sex=row["sex"],
                age_months_at_baseline=int(row["age_months_at_baseline"]),
                baseline_nutrition_status=row["baseline_nutrition_status"],
                has_urgent_clinical_alert=bool(row.get("has_urgent_clinical_alert", False)),
                urgent_alert_note=row.get("urgent_alert_note"),
                is_synthetic=bool(row.get("is_synthetic", True)),
                data_source=row.get("data_source") or "SYNTHETIC_POSHAN_DEMO",
            )
        )

    if new_children:
        db.session.add_all(new_children)
        db.session.flush()
        for ch in new_children:
            existing_children[ch.child_code] = ch

    # 3. Measurements
    existing_measurement_codes = {
        m_code for (m_code,) in db.session.query(Measurement.measurement_code).all()
    }
    seen_measurements = set(existing_measurement_codes)
    new_measurements: list[Measurement] = []

    for row in raw_measurements:
        err = _validate_measurement(row, set(existing_children.keys()), set(existing_centres.keys()))
        if err:
            validation_errors.append({"resource": "measurements", "id": row.get("measurement_code"), "error": err})
            continue
        code = row["measurement_code"].strip()
        if code in seen_measurements:
            skipped_count += 1
            continue
        seen_measurements.add(code)
        is_missing = bool(row.get("is_missing", False))
        new_measurements.append(
            Measurement(
                measurement_code=code,
                child_id=existing_children[row["child_code"].strip()].id,
                centre_id=existing_centres[row["centre_code"].strip()],
                visit_month=row["visit_month"].strip(),
                visit_index=int(row["visit_index"]),
                scheduled_date=_parse_iso_date(row["scheduled_date"]),
                measurement_date=None if is_missing else _parse_iso_date(row.get("measurement_date")),
                age_months=int(row.get("age_months") or existing_children[row["child_code"].strip()].age_months_at_baseline),
                weight_kg=None if is_missing else round(float(row["weight_kg"]), 2),
                height_cm=None if is_missing else round(float(row["height_cm"]), 1),
                is_missing=is_missing,
                is_synthetic=bool(row.get("is_synthetic", True)),
                data_source=row.get("data_source") or "SYNTHETIC_POSHAN_DEMO",
            )
        )

    if new_measurements:
        db.session.bulk_save_objects(new_measurements)

    # 4. Referrals (ensure parent FollowUpCase exists for each imported tracker referral)
    existing_referral_codes = {
        r_code for (r_code,) in db.session.query(Referral.referral_code).all()
    }
    seen_referrals = set(existing_referral_codes)
    existing_case_codes = {
        c_code for (c_code,) in db.session.query(FollowUpCase.case_code).all()
    }
    imported_referrals = 0

    for row in raw_referrals:
        err = _validate_referral(row, set(existing_children.keys()))
        if err:
            validation_errors.append({"resource": "referrals", "id": row.get("referral_code"), "error": err})
            continue
        ref_code = row["referral_code"].strip()
        if ref_code in seen_referrals:
            skipped_count += 1
            continue
        seen_referrals.add(ref_code)

        child = existing_children[row["child_code"].strip()]
        open_case = (
            FollowUpCase.query.filter_by(child_id=child.id)
            .filter(FollowUpCase.status.notin_(["Closed", "CLOSED"]))
            .first()
        )
        if open_case is None:
            case_code = f"CASE-SYNC-{ref_code}"
            if case_code in existing_case_codes:
                case_code = f"CASE-SYNC-{child.child_code}-{len(existing_case_codes) + 1}"
            existing_case_codes.add(case_code)
            open_case = FollowUpCase(
                case_code=case_code,
                child_id=child.id,
                centre_id=child.centre_id,
                trigger_source="URGENT_BYPASS" if child.has_urgent_clinical_alert else "TRACKER_REFERRAL_SYNC",
                priority_level="URGENT" if child.has_urgent_clinical_alert else "HIGH",
                bypassed_verification=bool(child.has_urgent_clinical_alert),
                status="Referred",
                due_date=_parse_iso_date(row["referred_date"]),
                is_synthetic=bool(row.get("is_synthetic", True)),
            )
            db.session.add(open_case)
            db.session.flush()

        referral = Referral(
            referral_code=ref_code,
            case_id=open_case.id,
            child_id=child.id,
            facility_type=row["facility_type"],
            facility_name=row["facility_name"].strip(),
            reason=row["reason"].strip(),
            status=(row.get("status") or "PENDING").strip(),
            referred_date=_parse_iso_date(row["referred_date"]),
            notes=row.get("notes"),
            is_synthetic=bool(row.get("is_synthetic", True)),
        )
        db.session.add(referral)
        open_case.status = "Referred"
        db.session.add(CaseEvent(case_id=open_case.id, day=referral.referred_date, action="Tracker referral", detail=f"{referral.facility_name} · {referral.reason}"))
        imported_referrals += 1

    completed_at = datetime.now(timezone.utc)
    sync_run = SyncRun(
        source_name=client.source_name,
        status="SUCCESS",
        started_at=started_at,
        completed_at=completed_at,
        centres_imported=len(new_centres),
        children_imported=len(new_children),
        measurements_imported=len(new_measurements),
        referrals_imported=imported_referrals,
        records_skipped=skipped_count,
        validation_errors=len(validation_errors),
        message="Synchronisation completed",
    )
    db.session.add(sync_run)
    db.session.commit()

    return {
        "status": "success",
        "source_name": client.source_name,
        "synced_at": completed_at.isoformat(),
        "imported": {
            "centres": len(new_centres),
            "children": len(new_children),
            "measurements": len(new_measurements),
            "referrals": imported_referrals,
        },
        "skipped_duplicates": skipped_count,
        "validation_errors_count": len(validation_errors),
        "validation_errors_sample": validation_errors[:10],
        "database_totals": _get_database_totals(),
    }


def get_sync_status() -> dict:
    """Return latest successful sync timestamp and live database counts."""
    last_success = (
        SyncRun.query.filter_by(status="SUCCESS")
        .order_by(SyncRun.completed_at.desc(), SyncRun.id.desc())
        .first()
    )
    latest_run = SyncRun.query.order_by(SyncRun.id.desc()).first()
    recent_runs = [r.to_dict() for r in SyncRun.query.order_by(SyncRun.id.desc()).limit(10).all()]

    return {
        "status": "synced" if last_success else "never_synced",
        "last_successful_sync_at": (
            last_success.completed_at.isoformat() if last_success and last_success.completed_at else None
        ),
        "latest_run": latest_run.to_dict() if latest_run else None,
        "recent_runs": recent_runs,
        "database_totals": _get_database_totals(),
    }


def _get_database_totals() -> dict[str, int]:
    return {
        "centres": AnganwadiCentre.query.count(),
        "children": Child.query.count(),
        "measurements": Measurement.query.count(),
        "follow_up_cases": FollowUpCase.query.count(),
        "referrals": Referral.query.count(),
    }
