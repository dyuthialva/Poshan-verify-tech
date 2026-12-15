"""Prototype role-based access control (RBAC) for Poshan Verify.

Clearly scoped for single-instance competition/PoC demonstration only;
NOT production-grade identity management or government SSO.
"""

from __future__ import annotations

from functools import wraps

from flask import current_app, g, has_request_context, request, session

from app.utils.errors import AppError

ROLE_AWW = "AWW"
ROLE_SUPERVISOR = "SUPERVISOR"
ROLE_CDPO = "CDPO"
ROLE_HEALTHCARE = "HEALTHCARE"

ALL_ROLES = (ROLE_AWW, ROLE_SUPERVISOR, ROLE_CDPO, ROLE_HEALTHCARE)

ROLE_CATALOG = {
    ROLE_AWW: {
        "role": ROLE_AWW,
        "label": "Anganwadi Worker (AWW)",
        "description": "Views centre quality & child queues; records field assessments and requests exclusions.",
        "permissions": ["view_all", "case_assess", "exclusion_create"],
    },
    ROLE_SUPERVISOR: {
        "role": ROLE_SUPERVISOR,
        "label": "Sector Supervisor",
        "description": "Generates supervisory visits, records independent remeasurements, assigns/escalates cases, manages exclusions.",
        "permissions": [
            "view_all",
            "visit_generate",
            "visit_verify",
            "case_create",
            "case_assign",
            "case_assess",
            "case_escalate",
            "exclusion_create",
            "exclusion_revoke",
        ],
    },
    ROLE_HEALTHCARE: {
        "role": ROLE_HEALTHCARE,
        "label": "Healthcare Professional (ANM / MO)",
        "description": "Creates urgent/clinical follow-up cases, records assessments, referrals, outcomes, and closes cases.",
        "permissions": [
            "view_all",
            "case_create",
            "case_assess",
            "case_refer",
            "case_outcome",
            "case_close",
            "exclusion_create",
        ],
    },
    ROLE_CDPO: {
        "role": ROLE_CDPO,
        "label": "CDPO / Administrative Officer",
        "description": "Full programme oversight including tracker sync, supervisory audits, case closure, escalation, and exclusions.",
        "permissions": [
            "view_all",
            "tracker_sync",
            "visit_generate",
            "visit_verify",
            "case_create",
            "case_assign",
            "case_assess",
            "case_refer",
            "case_outcome",
            "case_escalate",
            "case_close",
            "exclusion_create",
            "exclusion_revoke",
        ],
    },
}


def resolve_current_actor() -> dict | None:
    """Resolve authenticated prototype actor from Flask session or X-Demo-Role header."""
    if not has_request_context():
        return None
    if not current_app.config.get("RBAC_ENABLED", True):
        return {"role": ROLE_CDPO, "actor_name": "Prototype CDPO", "auth_mode": "rbac_disabled"}

    sess_role = session.get("demo_role")
    if sess_role in ROLE_CATALOG:
        return {
            "role": sess_role,
            "actor_name": session.get("demo_actor_name") or ROLE_CATALOG[sess_role]["label"],
            "auth_mode": "prototype_session",
        }

    header_role = (request.headers.get("X-Demo-Role") or "").strip().upper()
    if header_role in ROLE_CATALOG and current_app.config.get("ALLOW_HEADER_ROLE_AUTH", True):
        return {
            "role": header_role,
            "actor_name": (request.headers.get("X-Demo-Actor") or "").strip() or ROLE_CATALOG[header_role]["label"],
            "auth_mode": "prototype_header",
        }
    return None


def get_current_role_info() -> dict:
    actor = resolve_current_actor()
    if actor is None:
        return {"authenticated": False, "role": None, "permissions": [], "prototype_only": True}
    meta = ROLE_CATALOG[actor["role"]]
    return {
        "authenticated": True,
        "role": actor["role"],
        "label": meta["label"],
        "actor_name": actor["actor_name"],
        "permissions": meta["permissions"],
        "auth_mode": actor["auth_mode"],
        "prototype_only": True,
    }


def require_permission(permission: str):
    """Decorator enforcing backend RBAC permission checks (returns 401 or 403)."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            actor = resolve_current_actor()
            if actor is None:
                raise AppError(
                    "Prototype authentication required. Sign in with a demo role first.",
                    status_code=401,
                    code="authentication_required",
                )
            perms = ROLE_CATALOG[actor["role"]]["permissions"]
            if permission not in perms:
                raise AppError(
                    f"Role '{actor['role']}' lacks permission '{permission}' for this action.",
                    status_code=403,
                    code="forbidden_role",
                )
            g.current_actor = actor
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def assert_case_action_permission(action: str) -> None:
    """Enforce fine-grained role permissions for each PATCH /api/cases/<id> action."""
    actor = resolve_current_actor()
    if actor is None:
        raise AppError(
            "Prototype authentication required. Sign in with a demo role first.",
            status_code=401,
            code="authentication_required",
        )
    action_perm_map = {
        "Assign": "case_assign",
        "Assessment": "case_assess",
        "Refer": "case_refer",
        "Outcome": "case_outcome",
        "Status": "case_assess",
        "Escalate": "case_escalate",
        "Close": "case_close",
    }
    needed = action_perm_map.get(action)
    if needed:
        perms = ROLE_CATALOG[actor["role"]]["permissions"]
        if needed not in perms:
            raise AppError(
                f"Role '{actor['role']}' is not permitted to perform case action '{action}'.",
                status_code=403,
                code="forbidden_role",
            )
