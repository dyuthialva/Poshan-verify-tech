from flask import Blueprint, request
from app.services import workflow as service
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
def create():
    return service.update(body()), 201


@bp.patch("/cases/<int:case_id>")
def edit(case_id):
    return service.update(body(), case_id)


@bp.get("/visits")
def visits():
    return service.visits()


@bp.post("/visits")
def generate():
    return service.generate(), 201


@bp.post("/visits/<int:visit_id>/verify")
def verify(visit_id):
    return service.verify(visit_id, body()), 201
