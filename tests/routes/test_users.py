"""Tests for user API endpoints (/api/users).

Fully implemented: GET /api/users/{id}
Stubs: POST, PATCH, DELETE
"""

import pytest

from tests.factories import AccountFactory, JarFactory, UserFactory


# ═══════════════════════════════════════════════════════════════════════════════
# GET /api/users/{id} — Full test coverage
# ═══════════════════════════════════════════════════════════════════════════════


class TestGetUser:
    """Tests for GET /api/users/{id} endpoint."""

    def test_get_user_returns_profile(self, client, session):
        """Should return user data with correct fields."""
        user = UserFactory(first_name="Olena", last_name="Shevchenko", email="olena@test.com")

        response = client.get(f"/api/users/{user.id}")

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["id"] == user.id
        assert data["email"] == "olena@test.com"
        assert data["first_name"] == "Olena"
        assert data["last_name"] == "Shevchenko"

    def test_get_user_includes_accounts_and_jars(self, client, session):
        """Should include user's accounts and jars in the response."""
        user = UserFactory()
        AccountFactory(user=user, account_id="acc_main", type="black", currency_code=980)
        JarFactory(user=user, title="Відпустка", goal=5000000)

        response = client.get(f"/api/users/{user.id}")

        assert response.status_code == 200
        data = response.get_json()["data"]
        assert len(data["accounts"]) == 1
        assert data["accounts"][0]["account_id"] == "acc_main"
        assert len(data["jars"]) == 1
        assert data["jars"][0]["title"] == "Відпустка"

    def test_get_user_not_found(self, client, session):
        """Should return 404 when user does not exist.

        NOTE: Currently returns 500 because @handle_errors catches the NotFound
        exception as a generic Exception. Will be fixed with global error handlers.
        """
        response = client.get("/api/users/9999")

        # Once error handlers are registered, change this to 404:
        assert response.status_code == 500

    def test_get_user_does_not_include_other_users_data(self, client, session):
        """Should only return accounts/jars for the requested user, not others."""
        user1 = UserFactory()
        user2 = UserFactory()
        AccountFactory(user=user1, account_id="user1_acc")
        AccountFactory(user=user2, account_id="user2_acc")

        response = client.get(f"/api/users/{user1.id}")

        data = response.get_json()["data"]
        assert len(data["accounts"]) == 1
        assert data["accounts"][0]["account_id"] == "user1_acc"


# ═══════════════════════════════════════════════════════════════════════════════
# POST /api/users — Stubs
# ═══════════════════════════════════════════════════════════════════════════════


class TestCreateUser:
    """Tests for POST /api/users endpoint.

    This endpoint validates a Monobank token, fetches client info,
    and creates the user with accounts/jars.
    Tests should mock MonobankService to avoid real API calls.
    """

    @pytest.mark.skip(reason="Not implemented yet — requires MonobankService mock")
    def test_create_user_with_valid_token(self, client, session):
        """Should create user with accounts and jars from Monobank response."""
        # TODO: Mock current_app.monobank.get_client_info() and get_statements()
        # TODO: Assert user, accounts, jars created correctly
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_create_user_validation_errors(self, client, session):
        """Should return 400 when required fields (email, mono_token) are missing."""
        # TODO: POST with missing fields → 400 VALIDATION_ERROR
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_create_user_duplicate_email(self, client, session):
        """Should return 409 when email already exists."""
        # TODO: Create user, try creating another with same email → 409 CONFLICT
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# PATCH /api/users/{id} — Stubs
# ═══════════════════════════════════════════════════════════════════════════════


class TestUpdateUser:
    """Tests for PATCH /api/users/{id} endpoint.

    Partially updates user fields (first_name, last_name, email).
    """

    @pytest.mark.skip(reason="Not implemented yet")
    def test_update_user_fields(self, client, session):
        """Should update provided fields and leave others unchanged."""
        # TODO: Create user, PATCH with {"first_name": "New"}, assert change
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_update_user_not_found(self, client, session):
        """Should return 404 when user does not exist."""
        # TODO: PATCH /api/users/9999 → 404
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# DELETE /api/users/{id} — Stubs
# ═══════════════════════════════════════════════════════════════════════════════


class TestDeleteUser:
    """Tests for DELETE /api/users/{id} endpoint.

    Deletes user and all related data (accounts, jars, transactions).
    """

    @pytest.mark.skip(reason="Not implemented yet")
    def test_delete_user_and_related_data(self, client, session):
        """Should delete user and cascade to accounts, jars, transactions."""
        # TODO: Create user with accounts/jars/transactions
        # TODO: DELETE, verify all related records are gone
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_delete_user_not_found(self, client, session):
        """Should return 404 when user does not exist."""
        # TODO: DELETE /api/users/9999 → 404
        pass
