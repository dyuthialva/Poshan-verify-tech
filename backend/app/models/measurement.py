"""Measurement database model preserving original reported values."""

from datetime import datetime, timezone

from app.extensions import db


class Measurement(db.Model):
    """Represents a monthly scheduled child growth measurement slot.

    Original weight/height values are kept immutable here; any independent
    remeasurements or corrections are recorded in VerificationRecord.
    Error-injection ground-truth labels are never stored in this table.
    """

    __tablename__ = "measurements"

    id = db.Column(db.Integer, primary_key=True)
    measurement_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    child_id = db.Column(db.Integer, db.ForeignKey("children.id"), nullable=False, index=True)
    centre_id = db.Column(db.Integer, db.ForeignKey("anganwadi_centres.id"), nullable=False, index=True)
    visit_month = db.Column(db.String(7), nullable=False, index=True)  # YYYY-MM
    visit_index = db.Column(db.Integer, nullable=False)  # 1..6
    scheduled_date = db.Column(db.Date, nullable=False)
    measurement_date = db.Column(db.Date, nullable=True)
    age_months = db.Column(db.Integer, nullable=False)
    weight_kg = db.Column(db.Float, nullable=True)
    height_cm = db.Column(db.Float, nullable=True)
    is_missing = db.Column(db.Boolean, nullable=False, default=False, index=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    data_source = db.Column(db.String(60), nullable=False, default="SYNTHETIC_POSHAN_DEMO")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    child = db.relationship("Child", back_populates="measurements")
    centre = db.relationship("AnganwadiCentre", back_populates="measurements")
    verification_records = db.relationship(
        "VerificationRecord",
        back_populates="measurement",
        lazy="select",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "measurement_code": self.measurement_code,
            "child_id": self.child_id,
            "centre_id": self.centre_id,
            "visit_month": self.visit_month,
            "visit_index": self.visit_index,
            "scheduled_date": self.scheduled_date.isoformat() if self.scheduled_date else None,
            "measurement_date": self.measurement_date.isoformat() if self.measurement_date else None,
            "age_months": self.age_months,
            "weight_kg": self.weight_kg,
            "height_cm": self.height_cm,
            "is_missing": self.is_missing,
            "is_synthetic": self.is_synthetic,
            "data_source": self.data_source,
        }
