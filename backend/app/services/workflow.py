from collections import defaultdict, Counter
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4
import random

from flask import current_app

from app.extensions import db
from app.models import (
    Child,
    Measurement,
    FollowUpCase,
    Referral,
    SupervisoryVisit,
    VerificationRecord,
)
from app.models.workflow import CaseEvent, EXCLUSION_KINDS, Exclusion
from app.services.quality_service import get_all_centre_quality_profiles
from app.utils.auth import resolve_current_actor
from app.utils.errors import AppError


def today():
    return (
        date.fromisoformat(current_app.config["DEMO_DATE"])
        if current_app.config.get("DEMO_DATE")
        else date.today()
    )


def _is_active_exclusion(ex: Exclusion, day: date) -> bool:
    return (
        ex.revoked_at is None
        and ex.kind in EXCLUSION_KINDS
        and ex.start <= day
        and (not ex.end or day <= ex.end)
    )


def screening(child_id=None):
    day = today()
    month = day.strftime("%Y-%m")
    months = sorted(
        {
            (day.replace(day=1) - timedelta(days=offset)).strftime("%Y-%m")
            for offset in range(160)
        }
    )[-6:]
    active_exclusions = [e for e in Exclusion.query.all() if _is_active_exclusion(e, day)]
    excluded_by_child = {e.child_id: e for e in active_exclusions}
    excluded = set(excluded_by_child.keys())

    query = Measurement.query.filter(Measurement.visit_month.between(months[0], month))
    children = Child.query
    if child_id is not None:
        query = query.filter_by(child_id=child_id)
        children = children.filter_by(id=child_id)
    records = defaultdict(dict)
    measured = Counter()
    distribution = defaultdict(Counter)
    for m in query.all():
        records[m.child_id][m.visit_month] = m
        if (
            not m.is_missing
            and m.weight_kg is not None
            and m.measurement_date
            and m.measurement_date <= day
        ):
            measured[m.visit_month] += 1
            distribution[m.centre_id][int(m.weight_kg)] += 1
    concerns = []
    excluded_children = []
    children = children.order_by(Child.id).all()
    for c in children:
        history = []
        previous = None
        drops = 0
        reasons = {}
        if c.has_urgent_clinical_alert:
            reasons["Urgent"] = c.urgent_alert_note or "Urgent source alert"
        m = None
        for key in months:
            m = records[c.id].get(key)
            weight = (
                m.weight_kg
                if m
                and not m.is_missing
                and m.measurement_date
                and m.measurement_date <= day
                else None
            )
            delta = (
                round(weight - previous, 2)
                if weight is not None and previous is not None
                else None
            )
            history.append(dict(month=key, kg=weight, change=delta))
            drops = drops + 1 if delta is not None and delta < 0 else 0
            if drops >= 2:
                reasons["Growth"] = (
                    f"Weight fell in consecutive months through {key}. Review measurements."
                )
            previous = weight
        if c.id in excluded:
            ex = excluded_by_child[c.id]
            excluded_children.append(
                dict(
                    id=c.id,
                    code=c.child_code,
                    name=c.full_name,
                    centre=c.centre.centre_code,
                    baseline_status=c.baseline_nutrition_status,
                    missed_current_month=previous is None,
                    exclusion=ex.to_dict(),
                )
            )
        elif (
            c.baseline_nutrition_status in ("SAM", "MAM")
            and previous is None
            and (m.scheduled_date if m else day.replace(day=15)) <= day
        ):
            reasons["Missing"] = (
                f"Previous {c.baseline_nutrition_status} · {month} measurement missed"
            )
        if reasons:
            rank = (
                0
                if "Urgent" in reasons
                else (
                    (1 if c.baseline_nutrition_status == "SAM" else 2)
                    if "Missing" in reasons
                    else 3
                )
            )
            concerns.append(
                dict(
                    id=c.id,
                    name=c.full_name,
                    code=c.child_code,
                    centre=c.centre.centre_code,
                    rank=rank,
                    reasons=reasons,
                    history=history,
                )
            )
    return dict(
        day=str(day),
        registered=len(children),
        coverage=[dict(month=k, count=measured[k]) for k in months],
        distribution={
            str(i): [dict(kg=k, count=v) for k, v in sorted(counts.items())]
            for i, counts in distribution.items()
        },
        concerns=sorted(concerns, key=lambda x: x["rank"]),
        excluded_count=len(excluded_children),
        excluded_children=excluded_children,
    )


def required(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise AppError(f"Enter {key}")
    return value.strip()


def _pending_referral(case: FollowUpCase):
    return next(
        (
            r
            for r in case.referrals
            if r.status != "COMPLETED" or not (r.notes or "").strip()
        ),
        None,
    )


def _is_overdue(case: FollowUpCase, day: date) -> bool:
    return bool(case.status not in ("Closed", "CLOSED") and case.due_date and case.due_date < day)


def cases():
    day = today()
    events = defaultdict(list)
    for e in CaseEvent.query.order_by(CaseEvent.id):
        events[e.case_id].append(dict(day=str(e.day), action=e.action, detail=e.detail))
    return [
        dict(
            c.to_dict(),
            name=c.child.full_name,
            code=c.child.child_code,
            events=events[c.id],
            referrals=[r.to_dict() for r in c.referrals],
            overdue=_is_overdue(c, day),
        )
        for c in FollowUpCase.query.order_by(FollowUpCase.id.desc())
    ]


def escalate_overdue_cases(trigger_source: str = "Automated check") -> dict:
    """Escalate eligible overdue cases once without creating duplicate escalation events."""
    day = today()
    grace_days = int(current_app.config.get("ESCALATION_GRACE_DAYS", 0))
    target_role = current_app.config.get("ESCALATION_TARGET_ROLE", "CDPO")
    cutoff = day - timedelta(days=grace_days)

    escalated_codes: list[str] = []
    for case in FollowUpCase.query.filter(FollowUpCase.status.notin_(["Closed", "CLOSED"])).all():
        if not case.due_date or case.due_date >= cutoff:
            continue
        if (case.escalation_level or 0) >= 1:
            continue
        already_logged = CaseEvent.query.filter_by(case_id=case.id, action="Escalated").first()
        if already_logged:
            continue
        case.escalation_level = 1
        case.escalated_at = datetime.combine(day, datetime.min.time())
        case.escalated_to_role = target_role
        if not _pending_referral(case):
            case.status = "Escalated"
        db.session.add(
            CaseEvent(
                case_id=case.id,
                day=day,
                action="Escalated",
                detail=f"{trigger_source} -> escalated to {target_role} (due {case.due_date})",
            )
        )
        escalated_codes.append(case.case_code)
    if escalated_codes:
        db.session.commit()
    return {"escalated_count": len(escalated_codes), "case_codes": escalated_codes, "target_role": target_role}


def update(data, case_id=None):
    day = today()
    actor = resolve_current_actor() if current_app else None
    actor_tag = f" [{actor['role']}]" if actor and actor.get("role") else ""
    if case_id is None:
        cid = data.get("child_id")
        rows = screening(cid)["concerns"] if type(cid) == int else []
        if not rows:
            raise AppError("Select a current concern")
        if (
            FollowUpCase.query.filter_by(child_id=cid)
            .filter(FollowUpCase.status.notin_(["Closed", "CLOSED"]))
            .first()
        ):
            raise AppError("There is an active case")
        row = rows[0]
        rank = row["rank"]
        case = FollowUpCase(
            child_id=cid,
            centre_id=db.session.get(Child, cid).centre_id,
            case_code="PV-" + uuid4().hex[:10],
            trigger_source=["Urgent", "Missing", "Missing", "Growth"][rank],
            priority_level=["URGENT", "HIGH", "HIGH", "MEDIUM"][rank],
            bypassed_verification=rank == 0,
            status="Open",
            due_date=day + timedelta(days=[0, 2, 3, 7][rank]),
            opened_at=datetime.combine(day, datetime.min.time()),
        )
        db.session.add(case)
        db.session.flush()
        action = "Opened"
        detail = " • ".join(row["reasons"].values()) + actor_tag
    else:
        case = db.get_or_404(FollowUpCase, case_id)
        if case.status in ("Closed", "CLOSED"):
            raise AppError("Case already closed")
        action = required(data, "action")
        pending = _pending_referral(case)
        if action == "Assign":
            case.assigned_role = required(data, "role")
            case.assigned_to = data.get("person") or None
            try:
                case.due_date = date.fromisoformat(required(data, "due"))
            except ValueError:
                raise AppError("Invalid deadline")
            if not pending:
                case.status = "Assigned"
            detail = (
                f"{case.assigned_role} {case.assigned_to or ''} · due {case.due_date}{actor_tag}"
            )
        elif action == "Assessment":
            detail = required(data, "note")
            plan = (data.get("follow_up_plan") or "").strip()
            if plan:
                case.follow_up_plan = plan
                detail = f"{detail} · Plan: {plan}"
            detail = f"{detail}{actor_tag}"
            if not pending:
                case.status = "Follow-up pending"
        elif action == "Refer" and not pending:
            facility = required(data, "facility")
            reason = required(data, "reason")
            fac_type = (data.get("facility_type") or "PHC").strip().upper()
            if fac_type not in ("NRC", "PHC", "CHC"):
                fac_type = "PHC"
            case.referrals.append(
                Referral(
                    child_id=case.child_id,
                    referral_code="R-" + uuid4().hex[:10],
                    facility_type=fac_type,
                    facility_name=facility,
                    reason=reason,
                    referred_date=day,
                )
            )
            case.status = "Referred"
            detail = f"{fac_type} {facility} · {reason}{actor_tag}"
        elif action == "Outcome" and pending:
            outcome_note = required(data, "note")
            pending.notes = outcome_note
            pending.status = "COMPLETED"
            pending.completed_date = day
            case.status = "Follow-up pending"
            detail = f"{outcome_note}{actor_tag}"
        elif action == "Escalate":
            if not _is_overdue(case, day):
                raise AppError("Only overdue non-closed cases can be escalated")
            if (case.escalation_level or 0) >= 1 or CaseEvent.query.filter_by(case_id=case.id, action="Escalated").first():
                raise AppError("Case has already been escalated")
            target_role = (data.get("target_role") or current_app.config.get("ESCALATION_TARGET_ROLE", "CDPO")).strip()
            reason = (data.get("note") or f"Overdue beyond {case.due_date}").strip()
            case.escalation_level = 1
            case.escalated_at = datetime.combine(day, datetime.min.time())
            case.escalated_to_role = target_role
            if not pending:
                case.status = "Escalated"
            detail = f"Escalated to {target_role}: {reason}{actor_tag}"
        elif action == "Status":
            detail = required(data, "status")
            allowed = (
                ["Referred", "Outcome pending"]
                if pending
                else ["Open", "Follow-up pending"]
                + (["Assigned"] if case.assigned_role else [])
                + (["Escalated"] if (case.escalation_level or 0) >= 1 else [])
            )
            if detail not in allowed:
                raise AppError("Use the appropriate referral or closure action")
            case.status = detail
            detail = f"{detail}{actor_tag}"
        elif action == "Close":
            if pending:
                raise AppError("Document referral outcome first")
            if not CaseEvent.query.filter_by(
                case_id=case.id, action="Assessment"
            ).first():
                raise AppError("Record assessment first")
            closure_note = required(data, "note")
            plan = (data.get("follow_up_plan") or "").strip()
            if plan:
                case.follow_up_plan = plan
            case.outcome_notes = closure_note
            case.status = "Closed"
            case.closed_at = datetime.combine(day, datetime.min.time())
            detail = f"{closure_note}" + (f" · Follow-up plan: {plan}" if plan else "") + actor_tag
        else:
            raise AppError("Invalid action for this case")
    db.session.add(CaseEvent(case_id=case.id, day=day, action=action, detail=detail))
    db.session.commit()
    return case.to_dict()


def list_exclusions() -> list[dict]:
    return [ex.to_dict() for ex in Exclusion.query.order_by(Exclusion.id.desc()).all()]


def create_exclusion(data: dict) -> dict:
    cid = data.get("child_id")
    if not isinstance(cid, int):
        raise AppError("Select a valid child_id")
    child = db.session.get(Child, cid)
    if not child:
        raise AppError("Child not found", status_code=404, code="child_not_found")
    kind = required(data, "kind").lower()
    if kind not in EXCLUSION_KINDS:
        raise AppError("Select a valid documented exclusion reason")
    try:
        start_dt = date.fromisoformat(required(data, "start"))
    except ValueError:
        raise AppError("Invalid start date")
    end_raw = data.get("end")
    end_dt = None
    if isinstance(end_raw, str) and end_raw.strip():
        try:
            end_dt = date.fromisoformat(end_raw.strip())
        except ValueError:
            raise AppError("Invalid end date")
        if end_dt < start_dt:
            raise AppError("End date must be on or after start date")
    notes = required(data, "notes")
    actor = resolve_current_actor() if current_app else None
    recorded_by = (data.get("recorded_by") or (actor["actor_name"] if actor else None) or "Staff").strip()
    recorded_role = (actor["role"] if actor else None) or data.get("recorded_role")
    ex = Exclusion(
        child_id=child.id,
        kind=kind,
        start=start_dt,
        end=end_dt,
        recorded_by=recorded_by,
        recorded_role=recorded_role,
        notes=notes,
    )
    db.session.add(ex)
    db.session.commit()
    return ex.to_dict()


def revoke_exclusion(excl_id: int) -> dict:
    ex = db.get_or_404(Exclusion, excl_id)
    if ex.revoked_at is not None:
        raise AppError("Exclusion already revoked")
    ex.revoked_at = datetime.now(timezone.utc)
    if ex.end is None or ex.end > today():
        ex.end = today()
    db.session.commit()
    return ex.to_dict()


def visits():
    slots = (
        Measurement.query.filter_by(
            visit_month=today().strftime("%Y-%m"), is_missing=False
        )
        .filter(Measurement.measurement_date <= today())
        .order_by(Measurement.id)
    )
    options = defaultdict(list)
    for m in slots:
        options[m.centre_id].append(dict(id=m.id, code=m.child_id, kg=m.weight_kg))
    return [
        dict(
            v.to_dict(),
            centre=v.centre.centre_code,
            options=options[v.centre_id],
            results=[
                dict(
                    r.to_dict(),
                    difference=round(r.verified_weight_kg - r.original_weight_kg, 2),
                )
                for r in v.verification_records
            ],
        )
        for v in SupervisoryVisit.query.order_by(SupervisoryVisit.id.desc())
    ]


def generate(seed=None):
    planned = {v.centre_id for v in SupervisoryVisit.query.filter_by(status="PLANNED")}
    eligible = {
        m[0]
        for m in db.session.query(Measurement.centre_id)
        .filter_by(visit_month=today().strftime("%Y-%m"), is_missing=False)
        .filter(Measurement.measurement_date <= today())
        .distinct()
    } - planned
    pool = [
        p
        for p in get_all_centre_quality_profiles()["centres"]
        if p["centre_id"] in eligible
    ]
    selected = []
    if pool and pool[0]["independent_warning_count"]:
        selected.append(("TARGETED", pool.pop(0)))
    if pool:
        selected.append(("RANDOM", random.Random(seed).choice(pool)))
    if not selected:
        raise AppError("No additional centres with current measurements available")
    actor = resolve_current_actor() if current_app else None
    sup_name = (actor["actor_name"] if actor else None) or "Sector supervisor"
    for kind, p in selected:
        db.session.add(
            SupervisoryVisit(
                visit_code=uuid4().hex[:12],
                centre_id=p["centre_id"],
                visit_type=kind,
                scheduled_date=today(),
                supervisor_name=sup_name,
            )
        )
    db.session.commit()
    return dict(created=len(selected))


def verify(visit_id, data):
    v = db.get_or_404(SupervisoryVisit, visit_id)
    m = (
        Measurement.query.filter_by(
            id=data.get("measurement_id"),
            centre_id=v.centre_id,
            is_missing=False,
            visit_month=today().strftime("%Y-%m"),
        )
        .filter(Measurement.measurement_date <= today())
        .first()
    )
    if not m or v.status != "PLANNED":
        raise AppError("Choose an available visit and measurement")
    try:
        kg = float(data.get("kg"))
    except (TypeError, ValueError):
        raise AppError("Enter weight in kg")
    if not 0 < kg <= 60:
        raise AppError("Check weight in kg")
    note = (data.get("issue") or "").strip()
    diff = round(kg - m.weight_kg, 2)
    actor = resolve_current_actor() if current_app else None
    db.session.add(
        VerificationRecord(
            visit_id=v.id,
            centre_id=v.centre_id,
            child_id=m.child_id,
            measurement_id=m.id,
            original_weight_kg=m.weight_kg,
            verified_weight_kg=kg,
            equipment_fault_reported=bool(note),
            equipment_issue_note=note,
            verified_by=(actor["actor_name"] if actor else None) or v.supervisor_name,
            verification_status=(
                "EQUIPMENT_FAULT" if note else "DIFFERENCE" if diff else "CONFIRMED"
            ),
            verified_at=datetime.combine(today(), datetime.min.time()),
        )
    )
    v.status = "COMPLETED"
    v.completed_date = today()
    db.session.commit()
    return dict(difference=diff)
