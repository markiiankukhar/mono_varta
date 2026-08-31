"""User routes — CRUD endpoints for user management."""

import re
from http import HTTPStatus

from flask import Blueprint, request

from src.database import db
from src.middlewares import jwt_required, owner_required
from src.models import User

from src.utils.responses import error_response, handle_errors, success_response

users_bp = Blueprint("users", __name__, url_prefix="/api/users")

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


# @users_bp.route("", methods=["POST"])
# @jwt_required
# @handle_errors
# def create_user():
#     """Create a new user by validating their Monobank token.
#
#     Deprecated: use POST /api/auth/register + POST /api/users/<id>/bank-token instead.
#     """
#     # [small-fix]: if field is required - it's better to use ["<field_name>"] instead of .get("<field_name>")
#     data = request.get_json()
#     if not data:
#         return error_response("Request body must be JSON", code="INVALID_BODY", status_code=HTTPStatus.BAD_REQUEST)
#
#     try:
#         email = data["email"]
#         token = data["mono_token"]
#     except KeyError as e:
#         return error_response(
#             f"Missing required field: {e.args[0]}",
#             code="VALIDATION_ERROR",
#             status_code=HTTPStatus.BAD_REQUEST,
#         )
#
#         # Ця перевірка тепер потрібна тільки для випадків, коли передали порожній рядок (наприклад, "email": "")
#     if not email or not token:
#         return error_response(
#             "Both 'email' and 'mono_token' must not be empty",
#             code="VALIDATION_ERROR",
#             status_code=HTTPStatus.BAD_REQUEST,
#         )
#
#     if not EMAIL_RE.match(email):
#         return error_response(
#             "Invalid email format",
#             code="VALIDATION_ERROR",
#             status_code=HTTPStatus.BAD_REQUEST,
#         )
#
#     if User.query.filter_by(email=email).first():
#         return error_response(
#             "User with this email already exists",
#             code="CONFLICT",
#             status_code=HTTPStatus.CONFLICT,
#         )
#
#     try:
#         client_data = current_app.monobank.get_client_info(token)
#     except MonobankAPIError as e:
#         if e.status_code == HTTPStatus.FORBIDDEN:
#             return error_response("Invalid Monobank token", code="INVALID_TOKEN", status_code=HTTPStatus.BAD_REQUEST)
#
#         return error_response(e.message, code="EXTERNAL_SERVICE_ERROR", status_code=HTTPStatus.BAD_GATEWAY)
#
#     client_id = client_data.get("clientId")
#     mono_name = client_data.get("name", "")
#
#     name_parts = mono_name.strip().split(maxsplit=1)
#     first_name = name_parts[0] if name_parts else ""
#     last_name = name_parts[1] if len(name_parts) > 1 else ""
#
#     user = User(
#         email=email,
#         monobank_token=token,
#         client_id=client_id,
#         first_name=first_name,
#         last_name=last_name,
#     )
#     db.session.add(user)
#     db.session.flush()
#
#     for jar_data in client_data.get("jars", []):
#         db.session.add(
#             Jar(
#                 jar_id=jar_data.get("id"),
#                 user_id=user.id,
#                 title=jar_data.get("title"),
#                 description=jar_data.get("description"),
#                 currency_code=jar_data.get("currencyCode"),
#                 balance=jar_data.get("balance", 0),
#                 goal=jar_data.get("goal", 0),
#             )
#         )
#
#     for account_data in client_data.get("accounts", []):
#         db.session.add(
#             Account(
#                 account_id=account_data.get("id"),
#                 user_id=user.id,
#                 currency_code=account_data.get("currencyCode"),
#                 balance=account_data.get("balance", 0),
#                 credit_limit=account_data.get("creditLimit", 0),
#                 type=account_data.get("type"),
#                 iban=account_data.get("iban"),
#             )
#         )
#
#     db.session.commit()
#
#     for account in user.accounts:
#         sync_transactions.delay(account_id=account.id)
#
#     try:
#         callback_url = get_callback_url(current_app)
#         current_app.monobank.setup_webhook(user.monobank_token, callback_url)
#         user.monobank_webhook_verified = True
#         db.session.commit()
#         current_app.logger.info(f"Successfully registered webhook for user {user.id}")
#     except Exception as e:
#         user.monobank_webhook_verified = False
#         db.session.commit()
#         current_app.logger.error(f"Failed to setup webhook for user {user.id}: {str(e)}")
#
#     return success_response(
#         data={"user_id": user.id, "email": user.email},
#         message="User created. Transactions are being synced in the background.",
#         status_code=HTTPStatus.CREATED,
#     )
#

@users_bp.route("/<int:requested_id>", methods=["GET"])
@jwt_required
@owner_required
@handle_errors
def get_user(requested_id: int):
    """Get user profile with accounts and jars."""
    user = User.query.filter_by(id=requested_id).first()

    if not user:
        return error_response(
            message="User not found",
            code="NOT_FOUND",
            status_code=HTTPStatus.NOT_FOUND,
        )

    return success_response(data=user.to_dict(include_relations=True))


@users_bp.route("/<int:requested_id>", methods=["PATCH"])
@jwt_required
@owner_required
@handle_errors
def update_user(requested_id: int):
    """Partially update user info (first_name, last_name, email)."""
    #  [small-fix]: get_or_404 probably returns unexpected response
    # better to use existing approach:
    user = User.query.filter_by(id=requested_id).first()

    if not user:
        return error_response(
            message="User not found",
            code="NOT_FOUND",
            status_code=HTTPStatus.NOT_FOUND,
        )

    data = request.get_json() or {}
    if "first_name" in data:
        user.first_name = data["first_name"]
    if "last_name" in data:
        user.last_name = data["last_name"]

    if "email" in data:
        new_email = data["email"]
        # Syntax validation: ensures new_email is not empty and matches the valid format (user@domain.com)
        # to prevent saving corrupted data that would break future /login attempts
        if not new_email or not EMAIL_RE.match(new_email):
            return error_response(
                message="Invalid email format",
                code="VALIDATION_ERROR",
                status_code=HTTPStatus.BAD_REQUEST,
            )

        # Uniqueness check: prevents creating duplicate user accounts with the same email in the database
        existing_user = User.query.filter(User.email == new_email, User.id != requested_id).first()
        if existing_user:
            return error_response(
                message="User with this email already exists",
                code="CONFLICT",  # краще змінити на CONFLICT для уніфікації
                status_code=HTTPStatus.CONFLICT,
            )
        user.email = new_email

        existing_user = User.query.filter(User.email == new_email, User.id != requested_id).first()
        if existing_user:
            return error_response(
                message="User with this email already exists",
                code="USER_ALREADY_EXISTS",
                status_code=HTTPStatus.CONFLICT,
            )
        user.email = new_email

    db.session.commit()

    #  [small-fix]: you need to refresh user from database before returning to have up-to-date values
    db.session.refresh(user)
    return success_response(
        data=user.to_dict(),
        message="User updated successfully",
    )


@users_bp.route("/<int:requested_id>", methods=["DELETE"])
@jwt_required
@owner_required
@handle_errors
def delete_user(requested_id: int):
    """Delete user and all related data."""
    user = User.query.filter_by(id=requested_id).first()
    if not user:
        return error_response(
            message="User not found",
            code="NOT_FOUND",
            status_code=HTTPStatus.NOT_FOUND,
        )

    db.session.delete(user)
    db.session.commit()

    return success_response(message=f"User {requested_id} deleted successfully")
