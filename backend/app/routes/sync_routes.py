"""Synchronisation API routes for Poshan Verify."""

from flask import Blueprint, jsonify

from app.services.sync_service import get_sync_status, sync_from_tracker

sync_bp = Blueprint("sync", __name__, url_prefix="/api/sync")


@sync_bp.post("")
def trigger_sync():
    """Import synthetic records from the tracker integration boundary."""
    result = sync_from_tracker()
    return jsonify(result), 200


@sync_bp.get("/status")
def sync_status():
    """Return the latest synchronisation status and live database counts."""
    return jsonify(get_sync_status()), 200
