"""Health check service verifying live database connectivity."""

from datetime import datetime, timezone

from flask import current_app
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db


def get_health_status() -> tuple[dict, int]:
    """Verify database connectivity and return live backend health status."""
    db_status = "connected"
    overall_status = "ok"
    http_status = 200

    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db_status = "disconnected"
        overall_status = "degraded"
        http_status = 503

    payload = {
        "status": overall_status,
        "service": "poshan-verify-backend",
        "environment": current_app.config.get("ENVIRONMENT_NAME", "unknown"),
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return payload, http_status
