"""SyncRun model recording synchronization history with the tracker source."""

from datetime import datetime, timezone

from app.extensions import db


class SyncRun(db.Model):
    """Stores metadata and record counts for each synchronization run."""

    __tablename__ = "sync_runs"

    id = db.Column(db.Integer, primary_key=True)
    source_name = db.Column(db.String(80), nullable=False, default="SIMULATED_POSHAN_TRACKER")
    status = db.Column(db.String(20), nullable=False, default="SUCCESS")  # SUCCESS or FAILED
    started_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    completed_at = db.Column(db.DateTime, nullable=True)
    centres_imported = db.Column(db.Integer, nullable=False, default=0)
    children_imported = db.Column(db.Integer, nullable=False, default=0)
    measurements_imported = db.Column(db.Integer, nullable=False, default=0)
    referrals_imported = db.Column(db.Integer, nullable=False, default=0)
    records_skipped = db.Column(db.Integer, nullable=False, default=0)
    validation_errors = db.Column(db.Integer, nullable=False, default=0)
    message = db.Column(db.String(255), nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source_name": self.source_name,
            "status": self.status,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "centres_imported": self.centres_imported,
            "children_imported": self.children_imported,
            "measurements_imported": self.measurements_imported,
            "referrals_imported": self.referrals_imported,
            "records_skipped": self.records_skipped,
            "validation_errors": self.validation_errors,
            "message": self.message,
        }
