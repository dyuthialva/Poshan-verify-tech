"""Prototype authentication and role inspection routes."""

from flask import Blueprint, current_app, jsonify, request, session

from app.utils.auth import ROLE_CATALOG, get_current_role_info
from app.utils.errors import AppError

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.get("/roles")
def list_roles():
    """Return available prototype roles and permission matrices (no real credentials)."""
    return jsonify(
        {
            "prototype_only": True,
            "note": "Prototype demonstration roles only; not production SSO or government authentication.",
            "roles": list(ROLE_CATALOG.values()),
        }
    ), 200


@auth_bp.get("/me")
def current_user():
    """Return current authenticated prototype role and permissions."""
    return jsonify(get_current_role_info()), 200


@auth_bp.post("/login")
def login():
    """Authenticate as one of the prototype roles using demo passcode."""
    data = request.get_json(silent=True) or {}
    role = str(data.get("role") or "").strip().upper()
    passcode = str(data.get("passcode") or "").strip()
    actor_name = str(data.get("actor_name") or "").strip()

    if role not in ROLE_CATALOG:
        raise AppError("Select a valid prototype role.", status_code=400, code="invalid_role")

    expected = current_app.config.get("PROTOTYPE_ROLE_PASSCODES", {}).get(role)
    if expected and passcode != expected:
        raise AppError("Invalid prototype passcode for selected role.", status_code=401, code="invalid_passcode")

    session["demo_role"] = role
    session["demo_actor_name"] = actor_name or ROLE_CATALOG[role]["label"]
    return jsonify(get_current_role_info()), 200


@auth_bp.post("/logout")
def logout():
    """Clear prototype session."""
    session.pop("demo_role", None)
    session.pop("demo_actor_name", None)
    return jsonify(get_current_role_info()), 200
