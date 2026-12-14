"""Simulated Poshan Tracker API routes (mock external data source)."""

from flask import Blueprint, jsonify, request

from app.integrations.mock_tracker_provider import (
    list_tracker_centres,
    list_tracker_children,
    list_tracker_measurements,
    list_tracker_referrals,
)
from app.utils.errors import AppError

mock_tracker_bp = Blueprint("mock_tracker", __name__, url_prefix="/mock-tracker")


def _parse_query_params() -> tuple[str | None, int | None, int]:
    centre_code = request.args.get("centre_code")
    raw_limit = request.args.get("limit")
    raw_offset = request.args.get("offset", "0")

    limit: int | None = None
    if raw_limit is not None:
        try:
            limit = int(raw_limit)
        except ValueError as exc:
            raise AppError("Query parameter 'limit' must be an integer.", status_code=400, code="invalid_query_param") from exc
        if limit < 1:
            raise AppError("Query parameter 'limit' must be >= 1.", status_code=400, code="invalid_query_param")

    try:
        offset = int(raw_offset)
    except ValueError as exc:
        raise AppError("Query parameter 'offset' must be an integer.", status_code=400, code="invalid_query_param") from exc
    if offset < 0:
        raise AppError("Query parameter 'offset' must be >= 0.", status_code=400, code="invalid_query_param")

    return centre_code, limit, offset


@mock_tracker_bp.get("/centres")
def get_mock_centres():
    centre_code, limit, offset = _parse_query_params()
    return jsonify(list_tracker_centres(centre_code=centre_code, limit=limit, offset=offset)), 200


@mock_tracker_bp.get("/children")
def get_mock_children():
    centre_code, limit, offset = _parse_query_params()
    return jsonify(list_tracker_children(centre_code=centre_code, limit=limit, offset=offset)), 200


@mock_tracker_bp.get("/measurements")
def get_mock_measurements():
    centre_code, limit, offset = _parse_query_params()
    return jsonify(list_tracker_measurements(centre_code=centre_code, limit=limit, offset=offset)), 200


@mock_tracker_bp.get("/referrals")
def get_mock_referrals():
    centre_code, limit, offset = _parse_query_params()
    return jsonify(list_tracker_referrals(centre_code=centre_code, limit=limit, offset=offset)), 200
