from flask import Blueprint, request

from app.models.workflow import EXCLUSION_KINDS
from app.services import workflow as service
from app.utils.auth import assert_case_action_permission, require_permission
from app.utils.errors import AppError

bp = Blueprint("workflow", __name__, url_prefix="/api")


def body():
    data = request.get_json()
    if not isinstance(data, dict):
        raise AppError("Expected object")
    return data


@bp.get("/priorities")
def priorities():
    return service.screening()


@bp.get("/cases")
def cases():
    return service.cases()


@bp.post("/cases")
@require_permission("case_create")
def create():
    return service.update(body()), 201


@bp.patch("/cases/<int:case_id>")
def edit(case_id):
    payload = body()
    action = str(payload.get("action") or "").strip()
    assert_case_action_permission(action)
    return service.update(payload, case_id)


@bp.post("/cases/escalate")
@require_permission("case_escalate")
def escalate_overdue():
    return service.escalate_overdue_cases(trigger_source="Manual escalation sweep"), 200


@bp.get("/exclusions")
def list_exclusions():
    return {
        "reasons": EXCLUSION_KINDS,
        "exclusions": service.list_exclusions(),
    }


@bp.post("/exclusions")
@require_permission("exclusion_create")
def create_exclusion():
    return service.create_exclusion(body()), 201


@bp.patch("/exclusions/<int:excl_id>/revoke")
@require_permission("exclusion_revoke")
def revoke_exclusion(excl_id):
    return service.revoke_exclusion(excl_id), 200


@bp.get("/visits")
def visits():
    return service.visits()


@bp.post("/visits")
@require_permission("visit_generate")
def generate():
    return service.generate(), 201


@bp.post("/visits/<int:visit_id>/verify")
@require_permission("visit_verify")
def verify(visit_id):
    return service.verify(visit_id, body()), 201
