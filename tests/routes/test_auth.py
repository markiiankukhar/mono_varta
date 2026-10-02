"""Tests for auth API endpoints (/api/auth)."""

import pytest
from src.models import User
from src.services.auth_service import AuthService


class TestRegister:
    """Tests for POST /api/auth/register."""

    def test_register_success(self, client, session):
        """Should create user and return token pair."""
        response = client.post("/api/auth/register", json={
            "email": "newuser@example.com",
            "password": "securepassword123",
            "first_name": "Іван",
            "last_name": "Франко"
        })

        assert response.status_code == 201
        data = response.get_json()["data"]

        assert "user_id" in data
        assert "access_token" in data
        assert "refresh_token" in data

        # Перевіряємо, що користувач дійсно з'явився в базі даних
        user = session.get(User, data["user_id"])
        assert user is not None
        assert user.email == "newuser@example.com"
        assert user.password_hash is not None

    def test_register_missing_fields(self, client, session):
        """Should return 400 when required fields are missing."""
        response = client.post("/api/auth/register", json={
            "email": "incomplete@example.com"
            # пропущено password
        })

        assert response.status_code == 400
        assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"

    def test_register_weak_password(self, client, session):
        """Should return 400 when password is too short (< 8 chars)."""
        response = client.post("/api/auth/register", json={
            "email": "weak@example.com",
            "password": "short"
        })

        assert response.status_code == 400
        assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"

    def test_register_duplicate_email(self, client, session):
        """Should return 409 when email already exists."""
        # Створюємо першого користувача
        user = User(email="duplicate@example.com")
        user.set_password("securepassword123")
        session.add(user)
        session.commit()

        # Намагаємося зареєструвати ще раз з тим самим email
        response = client.post("/api/auth/register", json={
            "email": "duplicate@example.com",
            "password": "anotherpassword123"
        })

        assert response.status_code == 409
        assert response.get_json()["error"]["code"] == "CONFLICT"


class TestLogin:
    """Tests for POST /api/auth/login."""

    def test_login_success(self, client, session):
        """Should return token pair for valid credentials."""
        user = User(email="loginuser@example.com")
        user.set_password("mypassword123")
        session.add(user)
        session.commit()

        response = client.post("/api/auth/login", json={
            "email": "loginuser@example.com",
            "password": "mypassword123"
        })

        assert response.status_code == 200
        data = response.get_json()["data"]

        assert data["user_id"] == user.id
        assert "access_token" in data
        assert "refresh_token" in data

    def test_login_wrong_password(self, client, session):
        """Should return 401 with generic error (don't reveal if email exists)."""
        user = User(email="secretuser@example.com")
        user.set_password("correctpassword")
        session.add(user)
        session.commit()

        response = client.post("/api/auth/login", json={
            "email": "secretuser@example.com",
            "password": "wrongpassword"
        })

        assert response.status_code == 401
        assert response.get_json()["error"]["code"] == "INVALID_CREDENTIALS"

    def test_login_nonexistent_email(self, client, session):
        """Should return 401 with the SAME error as wrong password."""
        response = client.post("/api/auth/login", json={
            "email": "nobody@example.com",
            "password": "somepassword"
        })

        assert response.status_code == 401
        assert response.get_json()["error"]["code"] == "INVALID_CREDENTIALS"


class TestRefresh:
    """Tests for POST /api/auth/refresh."""

    def test_refresh_success(self, client, session, app):
        """Should return new token pair and revoke old refresh token."""
        user = User(email="refreshuser@example.com")
        user.set_password("password123")
        session.add(user)
        session.commit()

        # Генеруємо початкову пару токенів через AuthService
        auth_service = AuthService(app.redis)
        tokens = auth_service.create_token_pair(user.id)

        # Робимо запит на оновлення токена
        response = client.post("/api/auth/refresh", json={
            "refresh_token": tokens["refresh_token"]
        })

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert "access_token" in data
        assert "refresh_token" in data

    def test_refresh_revoked_token(self, client, session, app):
        """Should return 401 when refresh token has been revoked."""
        user = User(email="revokeduser@example.com")
        user.set_password("password123")
        session.add(user)
        session.commit()

        auth_service = AuthService(app.redis)
        tokens = auth_service.create_token_pair(user.id)

        # Розшифровуємо і примусово відкликаємо токен
        payload = auth_service.decode_token(tokens["refresh_token"])
        auth_service.revoke_refresh_token(payload["jti"])

        # Пробуємо оновити токен, якого вже немає в Redis
        response = client.post("/api/auth/refresh", json={
            "refresh_token": tokens["refresh_token"]
        })

        assert response.status_code == 401
        assert response.get_json()["error"]["code"] == "TOKEN_REVOKED"


class TestLogout:
    """Tests for POST /api/auth/logout."""

    def test_logout_success(self, client, session, app):
        """Should revoke refresh token and return 200."""
        user = User(email="logoutuser@example.com")
        user.set_password("password123")
        session.add(user)
        session.commit()

        auth_service = AuthService(app.redis)
        tokens = auth_service.create_token_pair(user.id)

        # Виконуємо логаут
        response = client.post("/api/auth/logout", json={
            "refresh_token": tokens["refresh_token"]
        })

        assert response.status_code == 200

        # Перевіряємо, що після логауту токен дійсно став недійсним у Redis
        payload = auth_service.decode_token(tokens["refresh_token"])
        assert auth_service.is_refresh_token_valid(payload["jti"]) is False

    def test_logout_already_revoked(self, client, session, app):
        """Should return 200 even if token was already revoked (idempotent)."""
        # Створюємо справжній валідний токен, щоб декодер не падав через формат
        user = User(email="idempotent@example.com")
        user.set_password("password123")
        session.add(user)
        session.commit()

        auth_service = AuthService(app.redis)
        tokens = auth_service.create_token_pair(user.id)

        # Робимо логаут перший раз
        client.post("/api/auth/logout", json={"refresh_token": tokens["refresh_token"]})

        # Робимо логаут вдруге з тим самим токеном (повторне відкликання)
        response = client.post("/api/auth/logout", json={"refresh_token": tokens["refresh_token"]})

        # Має бути ідемпотентним і повертати 200
        assert response.status_code == 200