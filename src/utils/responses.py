"""Response helpers and error handling decorator."""

from functools import wraps
from http import HTTPStatus

from flask import current_app, jsonify
from sqlalchemy.exc import IntegrityError

from src.database import db


def success_response(data: dict | None = None, message: str = "OK", status_code: int = HTTPStatus.OK):
    """Standardized success response: {"data": {...}, "message": "..."}"""
    return jsonify({"data": data or {}, "message": message}), status_code


def error_response(
    message: str, code: str = "ERROR", status_code: int = HTTPStatus.BAD_REQUEST, details: dict | None = None
):
    """Standardized error response: {"error": {"code": "...", "message": "..."}}"""
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return jsonify(body), status_code


def handle_errors(f):
    """Catches DB errors and unexpected exceptions. Returns consistent JSON responses.

    Catches:
    - IntegrityError → 409 Conflict (duplicate email, token, etc.)
    - Generic Exception → 500 + logs traceback
    """

    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except IntegrityError:
            db.session.rollback()
            return error_response(
                "Resource already exists (duplicate email or token)",
                code="CONFLICT",
                status_code=HTTPStatus.CONFLICT,
            )
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Unhandled error in {f.__name__}: {e}", exc_info=True)
            return error_response(
                "Internal server error",
                code="INTERNAL_ERROR",
                status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    return decorated
