"""Auth routes — registration, login, token refresh, logout.

Endpoints:
    POST /api/auth/register  — create account (email + password only)
    POST /api/auth/login     — authenticate, get tokens
    POST /api/auth/refresh   — exchange refresh token for new token pair
    POST /api/auth/logout    — revoke refresh token

Design decision: registration is SEPARATE from bank linking.
    - Register creates a user with email+password (fast, no external API calls)
    - Linking a bank token is a second step (POST /api/users/<id>/bank-token)
    - This makes it easy to add other banks later without touching auth logic
"""
from http import HTTPStatus
from flask import Blueprint, request, current_app
from src.services.user_service import UserService
from src.services.auth_service import AuthService
from src.utils.responses import handle_errors, error_response, success_response

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
@handle_errors
def register():
    """Register a new user with email and password.

    Request body:
        {
            "email": "user@example.com",
            "password": "secure_password_123",
            "first_name": "Taras",       (optional)
            "last_name": "Shevchenko"    (optional)
        }

    Success response (201):
        {
            "data": {
                "user_id": 1,
                "access_token": "eyJ...",
                "refresh_token": "eyJ..."
            },
            "message": "Registration successful"
        }

    Steps to implement:
        1. Parse JSON body, validate email + password present
        2. Validate password strength (min 8 chars)
        3. Check email not already taken (User.query.filter_by(email=...).first())
        4. Create User: set email, first_name, last_name, call set_password(password)
        5. db.session.commit()
        6. Create token pair: AuthService(current_app.redis).create_token_pair(user.id)
        7. Return tokens + user_id with 201

    Error responses:
        - Missing fields → 400, VALIDATION_ERROR
        - Weak password → 400, VALIDATION_ERROR
        - Email taken → 409, CONFLICT
    """
    """Register a new user with email and password."""
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")

    # 1. Валідація наявності email та password
    if not email or not password:
        return error_response(
            message="Email and password are required",
            code="VALIDATION_ERROR",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    # 2. Перевірка довжини пароля
    if len(password) < 8:
        return error_response(
            message="Password must be at least 8 characters long",
            code="VALIDATION_ERROR",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    # 3. Перевірка унікальності email через UserService
    if UserService.email_exists(email):
        return error_response(
            message="User with this email already exists",
            code="CONFLICT",
            status_code=HTTPStatus.CONFLICT,
        )

    # 4. Створення користувача через UserService (лише email + password)
    user = UserService.create(email=email, password=password)

    # 5. Генерація токенів
    auth_service = AuthService(current_app.redis)
    tokens = auth_service.create_token_pair(user.id)

    # 6. Повернення відповіді
    return success_response(
        data={
            "user_id": user.id,
            "access_token": tokens["access_token"],
            "refresh_token": tokens["refresh_token"],
        },
        message="Registration successful",
        status_code=HTTPStatus.CREATED,
    )


@auth_bp.route("/login", methods=["POST"])
@handle_errors
def login():
    """Authenticate user with email and password, return token pair.

    Request body:
        {
            "email": "user@example.com",
            "password": "secure_password_123"
        }

    Success response (200):
        {
            "data": {
                "user_id": 1,
                "access_token": "eyJ...",
                "refresh_token": "eyJ..."
            },
            "message": "Login successful"
        }

    Steps to implement:
        1. Parse JSON body, validate email + password present
        2. Find user: User.query.filter_by(email=email).first()
        3. If not found OR user.check_password(password) is False → 401
           IMPORTANT: use the SAME error message for both cases (don't reveal if email exists)
        4. Create token pair: AuthService(current_app.redis).create_token_pair(user.id)
        5. Return tokens

    Error responses:
        - Missing fields → 400, VALIDATION_ERROR
        - Wrong credentials → 401, INVALID_CREDENTIALS (generic message!)
    """
    # YOUR CODE HERE
    """Authenticate user with email and password, return token pair."""
    # 1. Parse JSON body
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")

    # 2. Validate email + password present
    if not email or not password:
        return error_response(
            message="Email and password are required",
            code="VALIDATION_ERROR",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    # 3. Знаходження користувача через UserService та перевірка пароля
    user = UserService.get_by_email(email)
    if not user or not user.check_password(password):
        return error_response(
            message="Invalid email or password",
            code="INVALID_CREDENTIALS",
            status_code=HTTPStatus.UNAUTHORIZED,
        )

    # 4. Create token pair
    auth_service = AuthService(current_app.redis)
    tokens = auth_service.create_token_pair(user.id)

    # 5. Return tokens + user_id with 200 OK
    return success_response(
        data={
            "user_id": user.id,
            "access_token": tokens["access_token"],
            "refresh_token": tokens["refresh_token"],
        },
        message="Login successful",
        status_code=HTTPStatus.OK,
    )

@auth_bp.route("/refresh", methods=["POST"])
@handle_errors
def refresh():
    """Exchange a valid refresh token for a new token pair (rotation).

    Request body:
        {
            "refresh_token": "eyJ..."
        }

    Success response (200):
        {
            "data": {
                "access_token": "eyJ...",
                "refresh_token": "eyJ..."
            },
            "message": "Tokens refreshed"
        }

    Steps to implement:
        1. Parse JSON body, validate refresh_token present
        2. Decode the token: auth_service.decode_token(refresh_token)
        3. Verify payload["type"] == "refresh"
        4. Check jti exists in Redis: auth_service.is_refresh_token_valid(jti)
        5. Revoke old token: auth_service.revoke_refresh_token(jti)
        6. Issue new pair: auth_service.create_token_pair(payload["sub"])
        7. Return new tokens

    Why token rotation?
        If attacker steals a refresh token and uses it first, the real user's
        next refresh attempt will fail (old jti deleted). User knows something is wrong.

    Error responses:
        - Missing token → 400, VALIDATION_ERROR
        - Invalid/expired → 401, INVALID_TOKEN
        - Already revoked (jti not in Redis) → 401, TOKEN_REVOKED
    """
    # YOUR CODE HERE
    """Exchange a valid refresh token for a new token pair (rotation)."""
    # 1. Parse JSON body, validate refresh_token present
    data = request.get_json(silent=True) or {}
    refresh_token = data.get("refresh_token")

    if not refresh_token:
        return error_response(
            message="Refresh token is required",
            code="VALIDATION_ERROR",
            status_code=HTTPStatus.BAD_REQUEST,
        )

    auth_service = AuthService(current_app.redis)

    # 2 & 3. Decode the token and verify payload type
    payload = auth_service.decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        return error_response(
            message="Invalid or expired refresh token",
            code="INVALID_TOKEN",
            status_code=HTTPStatus.UNAUTHORIZED,
        )

    # 4. Check jti exists in Redis
    jti = payload.get("jti")
    if not jti or not auth_service.is_refresh_token_valid(jti):
        return error_response(
            message="Refresh token has been revoked or is invalid",
            code="TOKEN_REVOKED",
            status_code=HTTPStatus.UNAUTHORIZED,
        )

    # 5. Revoke old token
    auth_service.revoke_refresh_token(jti)

    # 6. Issue new pair (Token Rotation)
    user_id = payload.get("sub")
    new_tokens = auth_service.create_token_pair(user_id)

    # 7. Return new tokens with 200 OK
    return success_response(
        data={
            "access_token": new_tokens["access_token"],
            "refresh_token": new_tokens["refresh_token"],
        },
        message="Tokens refreshed",
        status_code=HTTPStatus.OK,
    )


@auth_bp.route("/logout", methods=["POST"])
@handle_errors
def logout():
    """Revoke the refresh token (end session).

    Request body:
        {
            "refresh_token": "eyJ..."
        }

    Success response (200):
        {
            "data": {},
            "message": "Logged out successfully"
        }

    Steps to implement:
        1. Parse JSON body, get refresh_token
        2. Decode it (ignore if expired — still delete from Redis)
        3. Revoke: auth_service.revoke_refresh_token(jti)
        4. Return success (even if token was already revoked — idempotent)

    Note: The access token remains valid until it expires.
    """
    """Revoke the refresh token (end session)."""
    """Revoke the refresh token (end session)."""
    # 1. Parse JSON body, get refresh_token
    data = request.get_json(silent=True) or {}
    refresh_token = data.get("refresh_token")

    if refresh_token:
        auth_service = AuthService(current_app.redis)
        # 2 & 3. Decode token (even if expired) and revoke jti from Redis
        payload = auth_service.decode_token(refresh_token)
        if payload and "jti" in payload:
            auth_service.revoke_refresh_token(payload["jti"])

    # 4. Return success (idempotence guarantee)
    return success_response(
        data={},
        message="Logged out successfully",
        status_code=HTTPStatus.OK,
    )
