"""Auth middlewares — decorators that run BEFORE route handlers.

These intercept the request, validate authentication/authorization,
and either allow the request to proceed or return an error.

Usage:
    from src.middlewares import jwt_required, owner_required

    @users_bp.route("/<int:requested_id>", methods=["GET"])
    @jwt_required
    @owner_required
    @handle_errors
    def get_user(requested_id: int):
        ...

Decorator order matters:
    @jwt_required   ← runs first: validates token, sets g.current_user
    @owner_required ← runs second: checks g.current_user.id == requested_id
    @handle_errors  ← runs third: catches exceptions from the route
"""

from functools import wraps
from http import HTTPStatus
from flask import current_app, g, request
import jwt

from src.services.auth_service import AuthService
from src.services.user_service import UserService
from src.utils.responses import error_response


def jwt_required(f):
    """Middleware: require a valid access token in the Authorization header.

    Sets g.current_user on success (accessible via UserService.get_current_user()).

    Steps to implement:
        1. Get the Authorization header from request.headers
        2. Check it starts with "Bearer " — if not, return 401
        3. Extract the token (everything after "Bearer ")
        4. Create an AuthService instance (needs current_app.redis)
        5. Call auth_service.decode_token(token)
        6. Verify payload["type"] == "access" (reject refresh tokens used as access)
        7. Load user from DB: UserService.get_by_id(payload["sub"])
        8. If user not found → 401
        9. Store user in g.current_user
        10. Call the original route function

    Error responses:
        - Missing header → 401, code="MISSING_TOKEN"
        - Invalid/expired → 401, code="INVALID_TOKEN"
        - User not found → 401, code="INVALID_TOKEN"

    Hints:
        - Use try/except around decode_token to catch jwt exceptions
        - Import jwt exceptions: jwt.ExpiredSignatureError, jwt.InvalidTokenError
        - from flask import current_app to get redis client
    """

    @wraps(f)
    def decorated(*args, **kwargs):
        # YOUR CODE HERE
        # 1. Get the Authorization header from request.headers
        auth_header = request.headers.get("Authorization")

        # 2. Check it starts with "Bearer " — if not, return 401
        if not auth_header or not auth_header.startswith("Bearer "):
            return error_response(
                "Missing or invalid Authorization header",
                code="MISSING_TOKEN",
                status_code=HTTPStatus.UNAUTHORIZED,
            )

        # 3. Extract the token
        token = auth_header.split(" ")[1]

        # 4. Create an AuthService instance
        auth_service = AuthService(current_app.redis)

        # 5. Decode token and handle jwt errors
        try:
            payload = auth_service.decode_token(token)
            current_app.logger.info(f"Decoded payload: {payload}")
        except Exception as e:
            current_app.logger.error(f"JWT Decode Error: {e}")
            return error_response(
                "Invalid or expired access token",
                code="INVALID_TOKEN",
                status_code=HTTPStatus.UNAUTHORIZED,
            )

        # 6. Verify payload["type"] == "access"
        if not payload or payload.get("type") != "access":
            return error_response(
                "Invalid token type",
                code="INVALID_TOKEN",
                status_code=HTTPStatus.UNAUTHORIZED,
            )

        # 7. Load user from DB
        user_id = payload.get("sub")
        user = UserService.get_by_id(user_id)

        # 8. If user not found → 401
        if not user:
            return error_response(
                "User not found",
                code="INVALID_TOKEN",
                status_code=HTTPStatus.UNAUTHORIZED,
            )

        # 9. Store user in g.current_user
        g.current_user = user

        # 10. Call the original route function
        return f(*args, **kwargs)

    return decorated


def owner_required(f):
    """Middleware: enforce that the authenticated user owns the requested resource.

    Must be placed AFTER @jwt_required (so g.current_user is already set).
    Compares g.current_user.id with the <int:requested_id> URL parameter.

    Steps to implement:
        1. Get requested_id from kwargs
        2. Compare g.current_user.id != requested_id
        3. If mismatch → return 403
        4. Otherwise → call the original function

    Hints:
        - kwargs["requested_id"] or request.view_args["requested_id"]
    """

    @wraps(f)
    def decorated(*args, **kwargs):
        # 1. Get requested_id from kwargs
        requested_id = kwargs.get("requested_id")

        # 2. Compare g.current_user.id != requested_id
        if not g.current_user or g.current_user.id != requested_id:
            # 3. If mismatch → return 403
            return error_response(
                "Access denied",
                code="FORBIDDEN",
                status_code=HTTPStatus.FORBIDDEN,
            )

        # 4. Otherwise → call the original function
        return f(*args, **kwargs)


    return decorated
