"""Child database model."""

from datetime import datetime, timezone

from app.extensions import db


class Child(db.Model):
    """Represents a synthetic child enrolled at an Anganwadi centre."""

    __tablename__ = "children"

    id = db.Column(db.Integer, primary_key=True)
    child_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    centre_id = db.Column(db.Integer, db.ForeignKey("anganwadi_centres.id"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    sex = db.Column(db.String(1), nullable=False)  # 'F' or 'M'
    age_months_at_baseline = db.Column(db.Integer, nullable=False)
    baseline_nutrition_status = db.Column(db.String(20), nullable=False, default="NORMAL")  # NORMAL, MAM, SAM
    has_urgent_clinical_alert = db.Column(db.Boolean, nullable=False, default=False)
    urgent_alert_note = db.Column(db.String(255), nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    data_source = db.Column(db.String(60), nullable=False, default="SYNTHETIC_POSHAN_DEMO")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    centre = db.relationship("AnganwadiCentre", back_populates="children")
    measurements = db.relationship("Measurement", back_populates="child", lazy="select", cascade="all, delete-orphan")
    follow_up_cases = db.relationship("FollowUpCase", back_populates="child", lazy="select", cascade="all, delete-orphan")
    referrals = db.relationship("Referral", back_populates="child", lazy="select", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "child_code": self.child_code,
            "centre_id": self.centre_id,
            "full_name": self.full_name,
            "sex": self.sex,
            "age_months_at_baseline": self.age_months_at_baseline,
            "baseline_nutrition_status": self.baseline_nutrition_status,
            "has_urgent_clinical_alert": self.has_urgent_clinical_alert,
            "urgent_alert_note": self.urgent_alert_note,
            "is_synthetic": self.is_synthetic,
            "data_source": self.data_source,
        }
