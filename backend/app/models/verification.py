"""Layer 1 models: supervisory visits and verification/remeasurement records."""

from datetime import datetime, timezone

from app.extensions import db


class SupervisoryVisit(db.Model):
    """Represents a targeted or random supervisory visit to an Anganwadi centre."""

    __tablename__ = "supervisory_visits"

    id = db.Column(db.Integer, primary_key=True)
    visit_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    centre_id = db.Column(db.Integer, db.ForeignKey("anganwadi_centres.id"), nullable=False, index=True)
    visit_type = db.Column(db.String(20), nullable=False, default="TARGETED")  # TARGETED or RANDOM
    status = db.Column(db.String(20), nullable=False, default="PLANNED")  # PLANNED, IN_PROGRESS, COMPLETED
    supervisor_name = db.Column(db.String(100), nullable=False)
    scheduled_date = db.Column(db.Date, nullable=False)
    completed_date = db.Column(db.Date, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    centre = db.relationship("AnganwadiCentre", back_populates="supervisory_visits")
    verification_records = db.relationship("VerificationRecord", back_populates="visit", lazy="select")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "visit_code": self.visit_code,
            "centre_id": self.centre_id,
            "visit_type": self.visit_type,
            "status": self.status,
            "supervisor_name": self.supervisor_name,
            "scheduled_date": self.scheduled_date.isoformat() if self.scheduled_date else None,
            "completed_date": self.completed_date.isoformat() if self.completed_date else None,
            "notes": self.notes,
            "is_synthetic": self.is_synthetic,
        }


class VerificationRecord(db.Model):
    """Stores independent remeasurements, equipment faults, and audited corrections."""

    __tablename__ = "verification_records"

    id = db.Column(db.Integer, primary_key=True)
    measurement_id = db.Column(db.Integer, db.ForeignKey("measurements.id"), nullable=False, index=True)
    visit_id = db.Column(db.Integer, db.ForeignKey("supervisory_visits.id"), nullable=True, index=True)
    centre_id = db.Column(db.Integer, db.ForeignKey("anganwadi_centres.id"), nullable=False, index=True)
    child_id = db.Column(db.Integer, db.ForeignKey("children.id"), nullable=False, index=True)
    original_weight_kg = db.Column(db.Float, nullable=True)
    original_height_cm = db.Column(db.Float, nullable=True)
    verified_weight_kg = db.Column(db.Float, nullable=True)
    verified_height_cm = db.Column(db.Float, nullable=True)
    verification_status = db.Column(
        db.String(30),
        nullable=False,
        default="PENDING",
    )  # PENDING, CONFIRMED, CORRECTED, EQUIPMENT_FAULT
    equipment_fault_reported = db.Column(db.Boolean, nullable=False, default=False)
    equipment_issue_note = db.Column(db.String(255), nullable=True)
    correction_reason = db.Column(db.String(255), nullable=True)
    verified_by = db.Column(db.String(100), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    measurement = db.relationship("Measurement", back_populates="verification_records")
    visit = db.relationship("SupervisoryVisit", back_populates="verification_records")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "measurement_id": self.measurement_id,
            "visit_id": self.visit_id,
            "centre_id": self.centre_id,
            "child_id": self.child_id,
            "original_weight_kg": self.original_weight_kg,
            "original_height_cm": self.original_height_cm,
            "verified_weight_kg": self.verified_weight_kg,
            "verified_height_cm": self.verified_height_cm,
            "verification_status": self.verification_status,
            "equipment_fault_reported": self.equipment_fault_reported,
            "equipment_issue_note": self.equipment_issue_note,
            "correction_reason": self.correction_reason,
            "verified_by": self.verified_by,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "is_synthetic": self.is_synthetic,
        }
