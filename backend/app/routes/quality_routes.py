"""Layer 1 VERIFY API routes (thin handlers delegating to quality_service)."""

from flask import Blueprint, jsonify, request

from app.services.quality_service import (
    get_all_centre_quality_profiles,
    get_centre_quality_profile,
    get_quality_summary,
)

quality_bp = Blueprint("quality", __name__, url_prefix="/api/quality")


@quality_bp.get("/centres")
def list_centre_quality():
    """Return calculated quality profiles for all centres."""
    priority_filter = request.args.get("priority")
    return jsonify(get_all_centre_quality_profiles(priority_filter=priority_filter)), 200


@quality_bp.get("/centres/<centre_id>")
def get_single_centre_quality(centre_id: str):
    """Return calculated quality profile for one centre (numeric id or centre_code)."""
    return jsonify(get_centre_quality_profile(centre_id)), 200


@quality_bp.get("/summary")
def quality_summary():
    """Return overall calculated Layer 1 data-quality summary."""
    return jsonify(get_quality_summary()), 200
