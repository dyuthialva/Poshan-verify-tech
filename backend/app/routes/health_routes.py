"""Health check API routes."""

from flask import Blueprint, jsonify

from app.services.health_service import get_health_status

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Return live application and SQLite database health status."""
    payload, status_code = get_health_status()
    return jsonify(payload), status_code
