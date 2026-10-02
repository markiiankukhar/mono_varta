"""Tests for user API endpoints (/api/users).

Fully implemented: GET, PATCH, DELETE /api/users/{id}
"""

import pytest

from src.models import User, Account, Jar
from tests.factories import AccountFactory, JarFactory, UserFactory


# ═══════════════════════════════════════════════════════════════════════════════
# GET /api/users/{id}
# ═══════════════════════════════════════════════════════════════════════════════

class TestGetUser:
    """Tests for GET /api/users/{id} endpoint."""

    def test_get_user_returns_profile(self, client, session, auth_headers):
        """Should return user data with correct fields."""
        user = UserFactory(first_name="Olena", last_name="Shevchenko", email="olena@test.com")
        headers = auth_headers(user.id)

        response = client.get(f"/api/users/{user.id}", headers=headers)

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["id"] == user.id
        assert data["email"] == "olena@test.com"
        assert data["first_name"] == "Olena"
        assert data["last_name"] == "Shevchenko"

    def test_get_user_includes_accounts_and_jars(self, client, session, auth_headers):
        """Should include user's accounts and jars in the response."""
        user = UserFactory()
        AccountFactory(user=user, account_id="acc_main", type="black", currency_code=980)
        JarFactory(user=user, title="Відпустка", goal=5000000)

        headers = auth_headers(user.id)
        response = client.get(f"/api/users/{user.id}", headers=headers)

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert len(data["accounts"]) == 1
        assert data["accounts"][0]["account_id"] == "acc_main"
        assert len(data["jars"]) == 1
        assert data["jars"][0]["title"] == "Відпустка"

    def test_get_user_forbidden(self, client, session, auth_headers):
        """Should return 403 when trying to access another user's profile."""
        user1 = UserFactory()
        user2 = UserFactory()

        # Авторизуємось як user1, але запитуємо профіль user2
        headers = auth_headers(user1.id)
        response = client.get(f"/api/users/{user2.id}", headers=headers)

        # Перевірка middleware @owner_required
        assert response.status_code == 403
        assert response.get_json()["error"]["code"] == "FORBIDDEN"


# ═══════════════════════════════════════════════════════════════════════════════
# PATCH /api/users/{id}
# ═══════════════════════════════════════════════════════════════════════════════

class TestUpdateUser:
    """Tests for PATCH /api/users/{id} endpoint."""

    def test_update_user_fields(self, client, session, auth_headers):
        """Should update provided fields and leave others unchanged."""
        user = UserFactory(first_name="Old", last_name="Name", email="old@example.com")
        headers = auth_headers(user.id)

        response = client.patch(f"/api/users/{user.id}", headers=headers, json={"first_name": "New"})

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["first_name"] == "New"
        assert data["last_name"] == "Name"
        assert data["email"] == "old@example.com"

        db_user = session.get(User, user.id)
        assert db_user.first_name == "New"

    def test_update_user_invalid_email(self, client, session, auth_headers):
        """Should return 400 for invalid email format."""
        user = UserFactory(email="valid@example.com")
        headers = auth_headers(user.id)

        response = client.patch(f"/api/users/{user.id}", headers=headers, json={"email": "invalid-email"})

        assert response.status_code == 400
        assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"

        db_user = session.get(User, user.id)
        assert db_user.email == "valid@example.com"

    def test_update_user_duplicate_email(self, client, session, auth_headers):
        """Should return 409 if new email belongs to someone else."""
        user1 = UserFactory(email="user1@example.com")
        user2 = UserFactory(email="user2@example.com")
        headers = auth_headers(user1.id)

        response = client.patch(f"/api/users/{user1.id}", headers=headers, json={"email": "user2@example.com"})

        assert response.status_code == 409
        assert response.get_json()["error"]["code"] == "CONFLICT"

    def test_update_user_forbidden(self, client, session, auth_headers):
        """Should return 403 when trying to update another user."""
        user1 = UserFactory()
        user2 = UserFactory()
        headers = auth_headers(user1.id)

        response = client.patch(f"/api/users/{user2.id}", headers=headers, json={"first_name": "Hacked"})

        assert response.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# DELETE /api/users/{id}
# ═══════════════════════════════════════════════════════════════════════════════

class TestDeleteUser:
    """Tests for DELETE /api/users/{id} endpoint."""

    def test_delete_user_and_related_data(self, client, session, auth_headers):
        """Should delete user and cascade to accounts, jars."""
        user = UserFactory()
        account = AccountFactory(user=user)
        jar = JarFactory(user=user)

        assert session.get(User, user.id) is not None

        headers = auth_headers(user.id)
        response = client.delete(f"/api/users/{user.id}", headers=headers)

        assert response.status_code == 200

        assert session.get(User, user.id) is None
        assert session.get(Account, account.id) is None
        assert session.get(Jar, jar.id) is None

    def test_delete_user_forbidden(self, client, session, auth_headers):
        """Should return 403 when trying to delete another user."""
        user1 = UserFactory()
        user2 = UserFactory()
        headers = auth_headers(user1.id)

        response = client.delete(f"/api/users/{user2.id}", headers=headers)

        assert response.status_code == 403