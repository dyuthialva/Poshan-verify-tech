from collections import defaultdict, Counter
from datetime import date, datetime, timedelta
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
from app.models.workflow import CaseEvent, Exclusion
from app.services.quality_service import get_all_centre_quality_profiles
from app.utils.errors import AppError


def today():
    return (
        date.fromisoformat(current_app.config["DEMO_DATE"])
        if current_app.config.get("DEMO_DATE")
        else date.today()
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
    excluded = {
        e.child_id
        for e in Exclusion.query.all()
        if e.kind in ("inactive", "transfer", "exception")
        and e.start <= day
        and (not e.end or day <= e.end)
    }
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
    children = children.order_by(Child.id).all()
    for c in children:
        history = []
        previous = None
        drops = 0
        reasons = {}
        if c.has_urgent_clinical_alert:
            reasons["Urgent"] = c.urgent_alert_note or "Urgent source alert"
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
        if (
            c.id not in excluded
            and c.baseline_nutrition_status in ("SAM", "MAM")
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
    )


def required(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise AppError(f"Enter {key}")
    return value.strip()


def cases():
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
            overdue=bool(c.status != "Closed" and c.due_date and c.due_date < today()),
        )
        for c in FollowUpCase.query.order_by(FollowUpCase.id.desc())
    ]


def update(data, case_id=None):
    day = today()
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
        detail = " • ".join(row["reasons"].values())
    else:
        case = db.get_or_404(FollowUpCase, case_id)
        if case.status in ("Closed", "CLOSED"):
            raise AppError("Case already closed")
        action = required(data, "action")
        pending = next(
            (
                r
                for r in case.referrals
                if r.status != "COMPLETED" or not (r.notes or "").strip()
            ),
            None,
        )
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
                f"{case.assigned_role} {case.assigned_to or ''} · due {case.due_date}"
            )
        elif action == "Assessment":
            detail = required(data, "note")
            if not pending:
                case.status = "Follow-up pending"
        elif action == "Refer" and not pending:
            facility = required(data, "facility")
            reason = required(data, "reason")
            case.referrals.append(
                Referral(
                    child_id=case.child_id,
                    referral_code="R-" + uuid4().hex[:10],
                    facility_name=facility,
                    reason=reason,
                    referred_date=day,
                )
            )
            case.status = "Referred"
            detail = f"{facility} · {reason}"
        elif action == "Outcome" and pending:
            detail = pending.notes = required(data, "note")
            pending.status = "COMPLETED"
            pending.completed_date = day
            case.status = "Follow-up pending"
        elif action == "Status":
            detail = required(data, "status")
            if detail not in (
                ["Referred", "Outcome pending"]
                if pending
                else ["Open", "Follow-up pending"]
                + (["Assigned"] if case.assigned_role else [])
            ):
                raise AppError("Use the appropriate referral or closure action")
            case.status = detail
        elif action == "Close":
            if pending:
                raise AppError("Document referral outcome first")
            if not CaseEvent.query.filter_by(
                case_id=case.id, action="Assessment"
            ).first():
                raise AppError("Record assessment first")
            detail = case.outcome_notes = required(data, "note")
            case.status = "Closed"
            case.closed_at = datetime.combine(day, datetime.min.time())
        else:
            raise AppError("Invalid action for this case")
    db.session.add(CaseEvent(case_id=case.id, day=day, action=action, detail=detail))
    db.session.commit()
    return case.to_dict()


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
    for kind, p in selected:
        db.session.add(
            SupervisoryVisit(
                visit_code=uuid4().hex[:12],
                centre_id=p["centre_id"],
                visit_type=kind,
                scheduled_date=today(),
                supervisor_name="Sector supervisor",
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
