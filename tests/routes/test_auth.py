"""Tests for auth API endpoints (/api/auth) and bank token linking (/api/users/me).

Stubs for: register, login, refresh, logout, link bank token.

Prerequisites before running these tests:
    1. Implement AuthService (src/services/auth_service.py)
    2. Implement jwt_required decorator (src/utils/auth.py)
    3. Implement auth routes (src/routes/auth.py)
    4. Uncomment auth_bp + users_me_bp registration in src/routes/__init__.py
    5. Uncomment Redis initialization in src/__init__.py
    6. Add fixtures: mock_redis, auth_headers (see conftest.py)
    7. Install: uv add pyjwt flask-bcrypt && uv add --extra test fakeredis
"""

import pytest

# ═══════════════════════════════════════════════════════════════════════════════
# POST /api/auth/register (email + password only, no bank token)
# ═══════════════════════════════════════════════════════════════════════════════


class TestRegister:
    """Tests for POST /api/auth/register."""

    @pytest.mark.skip(reason="Not implemented yet")
    def test_register_success(self, client, session):
        """Should create user and return token pair."""
        # POST with valid email + password
        # Assert 201, response has access_token + refresh_token
        # Assert user exists in DB with hashed password, no monobank_token yet
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_register_missing_fields(self, client, session):
        """Should return 400 when required fields are missing."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_register_weak_password(self, client, session):
        """Should return 400 when password is too short (< 8 chars)."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_register_duplicate_email(self, client, session):
        """Should return 409 when email already exists."""
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# POST /api/auth/login
# ═══════════════════════════════════════════════════════════════════════════════


class TestLogin:
    """Tests for POST /api/auth/login."""

    @pytest.mark.skip(reason="Not implemented yet")
    def test_login_success(self, client, session):
        """Should return token pair for valid credentials."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_login_wrong_password(self, client, session):
        """Should return 401 with generic error (don't reveal if email exists)."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_login_nonexistent_email(self, client, session):
        """Should return 401 with the SAME error as wrong password."""
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# POST /api/auth/refresh
# ═══════════════════════════════════════════════════════════════════════════════


class TestRefresh:
    """Tests for POST /api/auth/refresh."""

    @pytest.mark.skip(reason="Not implemented yet")
    def test_refresh_success(self, client, session):
        """Should return new token pair and revoke old refresh token."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_refresh_revoked_token(self, client, session):
        """Should return 401 when refresh token has been revoked."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_refresh_expired_token(self, client, session):
        """Should return 401 when refresh token is expired."""
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# POST /api/auth/logout
# ═══════════════════════════════════════════════════════════════════════════════


class TestLogout:
    """Tests for POST /api/auth/logout."""

    @pytest.mark.skip(reason="Not implemented yet")
    def test_logout_success(self, client, session):
        """Should revoke refresh token and return 200."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_logout_already_revoked(self, client, session):
        """Should return 200 even if token was already revoked (idempotent)."""
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# POST /api/users/me/bank-token (link Monobank or other bank)
# ═══════════════════════════════════════════════════════════════════════════════


class TestLinkBankToken:
    """Tests for POST /api/users/me/bank-token."""

    @pytest.mark.skip(reason="Not implemented yet")
    def test_link_monobank_token_success(self, client, session):
        """Should validate token, create accounts/jars, update user name."""
        # Requires: auth_headers fixture + mocked MonobankService
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_link_invalid_token(self, client, session):
        """Should return 400 when Monobank rejects the token."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_link_unsupported_provider(self, client, session):
        """Should return 400 for unknown provider (not 'monobank')."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_link_requires_auth(self, client, session):
        """Should return 401 when no JWT token is provided."""
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# Protected route access (integration with jwt_required)
# ═══════════════════════════════════════════════════════════════════════════════


class TestProtectedRoutes:
    """Tests verifying that routes reject unauthenticated requests."""

    @pytest.mark.skip(reason="Not implemented yet")
    def test_access_without_token(self, client, session):
        """Should return 401 when no Authorization header is present."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_access_with_invalid_token(self, client, session):
        """Should return 401 when token is malformed."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_access_other_users_data(self, client, session):
        """Should return 403 when accessing another user's resource."""
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_access_own_data(self, client, session):
        """Should return 200 when accessing your own resource."""
        pass
