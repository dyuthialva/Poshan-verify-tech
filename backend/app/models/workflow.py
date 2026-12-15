from datetime import datetime, timezone

from app.extensions import db


EXCLUSION_KINDS = {
    "migration": "Migration",
    "transfer": "Transfer to another centre",
    "temporary_absence": "Temporary absence",
    "caregiver_refusal": "Caregiver refusal",
    "measurement_not_possible": "Measurement not possible",
    "equipment_unavailable": "Equipment unavailable",
    # Backward-compatible aliases
    "inactive": "Inactive",
    "exception": "Documented exception",
}


class Exclusion(db.Model):
    """Dated source exceptions with reason, responsible actor, and audit trail."""

    id = db.Column(db.Integer, primary_key=True)
    child_id = db.Column(db.Integer, db.ForeignKey("children.id"), nullable=False)
    kind = db.Column(db.String(40), nullable=False)
    start = db.Column(db.Date, nullable=False)
    end = db.Column(db.Date)
    recorded_by = db.Column(db.String(100), nullable=True)
    recorded_role = db.Column(db.String(40), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    revoked_at = db.Column(db.DateTime, nullable=True)

    child = db.relationship("Child")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "child_id": self.child_id,
            "child_code": self.child.child_code if self.child else None,
            "child_name": self.child.full_name if self.child else None,
            "centre_code": self.child.centre.centre_code if (self.child and self.child.centre) else None,
            "kind": self.kind,
            "kind_label": EXCLUSION_KINDS.get(self.kind, self.kind),
            "start": self.start.isoformat() if self.start else None,
            "end": self.end.isoformat() if self.end else None,
            "recorded_by": self.recorded_by,
            "recorded_role": self.recorded_role,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
        }


class CaseEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("follow_up_cases.id"), nullable=False)
    day = db.Column(db.Date, nullable=False)
    action = db.Column(db.String(24), nullable=False)
    detail = db.Column(db.Text, nullable=False)
