"""Consistent JSON error types and Flask error handlers."""

from flask import jsonify
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    """Domain or application error serialized cleanly as JSON."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "bad_request",
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


def _error_payload(code: str, message: str, status: int, details: dict | None = None) -> dict:
    payload: dict = {
        "error": {
            "code": code,
            "message": message,
            "status": status,
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return payload


def register_error_handlers(app) -> None:
    """Register global handlers so all API errors return consistent JSON."""

    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        return jsonify(_error_payload(err.code, err.message, err.status_code, err.details)), err.status_code

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code = (err.name or "http_error").lower().replace(" ", "_")
        status = err.code or 500
        message = err.description or err.name or "HTTP error"
        return jsonify(_error_payload(code, message, status)), status

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled application error: %s", err)
        return jsonify(_error_payload("internal_server_error", "An unexpected server error occurred.", 500)), 500
