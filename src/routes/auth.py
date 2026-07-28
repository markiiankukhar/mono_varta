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

from flask import Blueprint

from src.utils.responses import handle_errors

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
    # YOUR CODE HERE
    raise NotImplementedError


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
    raise NotImplementedError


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
    raise NotImplementedError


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
    # YOUR CODE HERE
    raise NotImplementedError
