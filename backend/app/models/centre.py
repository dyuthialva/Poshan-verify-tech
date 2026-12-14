"""Anganwadi centre database model."""

from datetime import datetime, timezone

from app.extensions import db


class AnganwadiCentre(db.Model):
    """Represents a synthetic Anganwadi centre in the Poshan Verify PoC."""

    __tablename__ = "anganwadi_centres"

    id = db.Column(db.Integer, primary_key=True)
    centre_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    centre_name = db.Column(db.String(120), nullable=False)
    sector_name = db.Column(db.String(80), nullable=False)
    block_name = db.Column(db.String(80), nullable=False, default="Pragati Demo Block")
    target_children_count = db.Column(db.Integer, nullable=False, default=60)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    data_source = db.Column(db.String(60), nullable=False, default="SYNTHETIC_POSHAN_DEMO")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    children = db.relationship("Child", back_populates="centre", lazy="select", cascade="all, delete-orphan")
    measurements = db.relationship("Measurement", back_populates="centre", lazy="select", cascade="all, delete-orphan")
    supervisory_visits = db.relationship("SupervisoryVisit", back_populates="centre", lazy="select", cascade="all, delete-orphan")
    follow_up_cases = db.relationship("FollowUpCase", back_populates="centre", lazy="select", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "centre_code": self.centre_code,
            "centre_name": self.centre_name,
            "sector_name": self.sector_name,
            "block_name": self.block_name,
            "target_children_count": self.target_children_count,
            "is_synthetic": self.is_synthetic,
            "data_source": self.data_source,
        }
