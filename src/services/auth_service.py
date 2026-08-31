"""Authentication service — JWT token management + Redis refresh token storage.

Dependencies (install before implementing):
    uv add pyjwt

How JWT auth works in this app:
    1. User logs in → AuthService creates access_token + refresh_token
    2. access_token is stateless (validated by decoding, no DB/Redis check)
    3. refresh_token has a unique ID (jti) stored in Redis with TTL
    4. On refresh: verify jti exists in Redis → issue new pair → delete old jti
    5. On logout: delete jti from Redis → refresh token becomes unusable

Redis key pattern:
    "refresh:{jti}" → value: user_id, TTL: JWT_REFRESH_TOKEN_EXPIRES seconds
    This allows O(1) lookup and automatic expiry (Redis handles cleanup).

Config keys needed (add to src/config.py):
    JWT_SECRET_KEY       — secret for signing tokens (from .env)
    JWT_ALGORITHM        — "HS256" (default, symmetric)
    JWT_ACCESS_TOKEN_EXPIRES  — seconds (e.g., 604800 = 7 days)
    JWT_REFRESH_TOKEN_EXPIRES — seconds (e.g., 2592000 = 30 days)
"""


# [AUTH]: Uncomment after installing pyjwt:
import jwt
from datetime import datetime, timezone, timedelta
import uuid
from flask import current_app

class AuthService:
    """Handles JWT creation, validation, and refresh token lifecycle.

    Usage in routes:
        auth_service = AuthService(redis_client=current_app.redis)
        tokens = auth_service.create_token_pair(user_id=user.id)
        # tokens = {"access_token": "eyJ...", "refresh_token": "eyJ..."}
    """

    def __init__(self, redis_client):
        """
        Args:
            redis_client: Redis connection instance (from current_app.redis).
        """
        self.redis = redis_client

    def create_token_pair(self, user_id: int) -> dict:
        """Create both access and refresh tokens for a user.

        Returns:
            {"access_token": str, "refresh_token": str}

        Steps to implement:
            1. Get config values:
               - secret = current_app.config["JWT_SECRET_KEY"]
               - algorithm = current_app.config.get("JWT_ALGORITHM", "HS256")
               - access_expires = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]  (int seconds)
               - refresh_expires = current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]  (int seconds)

            2. Create access token payload:
               now = datetime.now(tz=timezone.utc)
               access_payload = {
                   "sub": user_id,
                   "type": "access",
                   "iat": now,
                   "exp": now + timedelta(seconds=access_expires),
               }

            3. Create refresh token payload (with unique jti for revocation):
               jti = str(uuid.uuid4())
               refresh_payload = {
                   "sub": user_id,
                   "type": "refresh",
                   "jti": jti,
                   "iat": now,
                   "exp": now + timedelta(seconds=refresh_expires),
               }

            4. Encode both tokens:
               access_token = jwt.encode(access_payload, secret, algorithm=algorithm)
               refresh_token = jwt.encode(refresh_payload, secret, algorithm=algorithm)

            5. Store refresh token jti in Redis (enables revocation):
               self.redis.setex(f"refresh:{jti}", refresh_expires, str(user_id))

            6. Return {"access_token": access_token, "refresh_token": refresh_token}
        """
        # YOUR CODE HERE
        # 1. Отримуємо налаштування з конфігурації Flask
        secret = current_app.config["JWT_SECRET_KEY"]
        algorithm = current_app.config.get("JWT_ALGORITHM", "HS256")
        access_expires = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]
        refresh_expires = current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]

        now = datetime.now(tz=timezone.utc)

        # 2. Формуємо payload для access_token
        access_payload = {
            "sub": str(user_id),
            "type": "access",
            "iat": now,
            "exp": now + timedelta(seconds=access_expires),
        }

        # 3. Формуємо payload для refresh_token із унікальним jti
        jti = str(uuid.uuid4())
        refresh_payload = {
            "sub": str(user_id),
            "type": "refresh",
            "jti": jti,
            "iat": now,
            "exp": now + timedelta(seconds=refresh_expires),
        }

        # 4. Кодуємо обидва токени
        access_token = jwt.encode(access_payload, secret, algorithm=algorithm)
        refresh_token = jwt.encode(refresh_payload, secret, algorithm=algorithm)

        # 5. Зберігаємо jti в Redis із тайм-аутом (TTL)
        self.redis.setex(f"refresh:{jti}", refresh_expires, str(user_id))

        # 6. Повертаємо пару токенів
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
        }
    def decode_token(self, token: str) -> dict:
        """Decode and validate a JWT token. Returns the payload dict.

        Steps to implement:
            1. Get config:
               secret = current_app.config["JWT_SECRET_KEY"]
               algorithm = current_app.config.get("JWT_ALGORITHM", "HS256")

            2. Decode:
               payload = jwt.decode(token, secret, algorithms=[algorithm])

            3. Return payload
               - If token is expired → jwt.ExpiredSignatureError is raised automatically
               - If token is invalid → jwt.InvalidTokenError is raised automatically
               - Let these exceptions propagate — the caller (middleware) handles them

        Returns:
            dict with keys: "sub" (user_id), "type" ("access"|"refresh"),
            "iat", "exp", and optionally "jti" (for refresh tokens)
        """
        # YOUR CODE HERE
        secret = current_app.config["JWT_SECRET_KEY"]
        algorithm = current_app.config.get("JWT_ALGORITHM", "HS256")

        # Розшифровуємо токен (помилки PyJWT прострочення/невалідності прокидаються далі)
        payload = jwt.decode(token, secret, algorithms=[algorithm])
        return payload

    def is_refresh_token_valid(self, jti: str) -> bool:
        """Check if refresh token jti exists in Redis (not revoked, not expired).

        Steps to implement:
            1. return self.redis.exists(f"refresh:{jti}") == 1

        Why this works:
            - If token was revoked → key was deleted → exists() returns 0
            - If token expired naturally → Redis TTL expired → key gone → returns 0
            - If token is valid → key exists → returns 1
        """
        # YOUR CODE HERE
        return self.redis.exists(f"refresh:{jti}") == 1

    def revoke_refresh_token(self, jti: str) -> None:
        """Delete refresh token jti from Redis (used on logout and token rotation).

        Steps to implement:
            1. self.redis.delete(f"refresh:{jti}")

        Notes:
            - Idempotent: deleting a non-existent key is a no-op
            - After this, is_refresh_token_valid(jti) returns False
            - The JWT itself is still "valid" cryptographically, but our app
              rejects it because the jti is no longer in Redis
        """
        # YOUR CODE HERE
        self.redis.delete(f"refresh:{jti}")