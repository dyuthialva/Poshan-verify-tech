"""Layer 3 models: follow-up cases and medical/nutrition referrals."""

from datetime import datetime, timezone

from app.extensions import db


class FollowUpCase(db.Model):
    """Represents a documented nutritional or clinical follow-up case for a child."""

    __tablename__ = "follow_up_cases"

    id = db.Column(db.Integer, primary_key=True)
    case_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    child_id = db.Column(db.Integer, db.ForeignKey("children.id"), nullable=False, index=True)
    centre_id = db.Column(db.Integer, db.ForeignKey("anganwadi_centres.id"), nullable=False, index=True)
    trigger_source = db.Column(db.String(30), nullable=False, default="GROWTH_DECLINE")
    priority_level = db.Column(db.String(20), nullable=False, default="MEDIUM")  # URGENT, HIGH, MEDIUM, LOW
    bypassed_verification = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(20), nullable=False, default="OPEN")  # OPEN, ASSIGNED, ASSESSED, REFERRED, ESCALATED, CLOSED
    assigned_role = db.Column(db.String(40), nullable=True)
    assigned_to = db.Column(db.String(100), nullable=True)
    due_date = db.Column(db.Date, nullable=True)
    follow_up_plan = db.Column(db.Text, nullable=True)
    escalation_level = db.Column(db.Integer, nullable=False, default=0)
    escalated_at = db.Column(db.DateTime, nullable=True)
    escalated_to_role = db.Column(db.String(40), nullable=True)
    outcome_notes = db.Column(db.Text, nullable=True)
    opened_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    closed_at = db.Column(db.DateTime, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    child = db.relationship("Child", back_populates="follow_up_cases")
    centre = db.relationship("AnganwadiCentre", back_populates="follow_up_cases")
    referrals = db.relationship("Referral", back_populates="case", lazy="select", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "case_code": self.case_code,
            "child_id": self.child_id,
            "centre_id": self.centre_id,
            "trigger_source": self.trigger_source,
            "priority_level": self.priority_level,
            "bypassed_verification": self.bypassed_verification,
            "status": self.status,
            "assigned_role": self.assigned_role,
            "assigned_to": self.assigned_to,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "follow_up_plan": self.follow_up_plan,
            "escalation_level": self.escalation_level,
            "escalated_at": self.escalated_at.isoformat() if self.escalated_at else None,
            "escalated_to_role": self.escalated_to_role,
            "outcome_notes": self.outcome_notes,
            "opened_at": self.opened_at.isoformat() if self.opened_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "is_synthetic": self.is_synthetic,
        }


class Referral(db.Model):
    """Represents a health/nutrition facility referral linked to a follow-up case."""

    __tablename__ = "referrals"

    id = db.Column(db.Integer, primary_key=True)
    referral_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    case_id = db.Column(db.Integer, db.ForeignKey("follow_up_cases.id"), nullable=False, index=True)
    child_id = db.Column(db.Integer, db.ForeignKey("children.id"), nullable=False, index=True)
    facility_type = db.Column(db.String(20), nullable=False, default="PHC")  # NRC, PHC, CHC
    facility_name = db.Column(db.String(120), nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="PENDING")  # PENDING, COMPLETED, FOLLOW_UP_NEEDED, CANCELLED
    referred_date = db.Column(db.Date, nullable=False)
    completed_date = db.Column(db.Date, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    case = db.relationship("FollowUpCase", back_populates="referrals")
    child = db.relationship("Child", back_populates="referrals")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "referral_code": self.referral_code,
            "case_id": self.case_id,
            "child_id": self.child_id,
            "facility_type": self.facility_type,
            "facility_name": self.facility_name,
            "reason": self.reason,
            "status": self.status,
            "referred_date": self.referred_date.isoformat() if self.referred_date else None,
            "completed_date": self.completed_date.isoformat() if self.completed_date else None,
            "notes": self.notes,
            "is_synthetic": self.is_synthetic,
        }
