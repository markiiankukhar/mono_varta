"""Tests for account and transaction API endpoints.

All tests are stubs — implement when routes are built.
"""

import pytest

from tests.factories import AccountFactory, TransactionFactory, UserFactory


class TestGetAccount:
    """Tests for GET /api/accounts/{account_id} endpoint."""

    @pytest.mark.skip(reason="Not implemented yet — route not built")
    def test_get_account_returns_details(self, client, session):
        """Should return account data (balance, currency, IBAN, type)."""
        # TODO: Create account, GET /api/accounts/{id} → 200 with all fields
        pass

    @pytest.mark.skip(reason="Not implemented yet — route not built")
    def test_get_account_not_found(self, client, session):
        """Should return 404 when account does not exist."""
        # TODO: GET /api/accounts/9999 → 404
        pass


class TestGetAccountTransactions:
    """Tests for GET /api/accounts/{account_id}/transactions endpoint."""

    @pytest.mark.skip(reason="Not implemented yet — route not built")
    def test_list_transactions(self, client, session):
        """Should return paginated transactions for the account."""
        # TODO: Create account with transactions
        # TODO: GET with ?limit=5&offset=0 → assert correct page
        pass

    @pytest.mark.skip(reason="Not implemented yet — route not built")
    def test_filter_by_mcc_and_date(self, client, session):
        """Should filter transactions by MCC code and date range."""
        # TODO: Create transactions with different MCCs and dates
        # TODO: GET with ?mcc=5411&date_from=...&date_to=... → only matching
        pass


class TestGetJar:
    """Tests for GET /api/jars/{jar_id} endpoint."""

    @pytest.mark.skip(reason="Not implemented yet — route not built")
    def test_get_jar_returns_details(self, client, session):
        """Should return jar data (title, balance, goal)."""
        # TODO: Create jar, GET /api/jars/{id} → 200 with fields
        pass

    @pytest.mark.skip(reason="Not implemented yet — route not built")
    def test_get_jar_not_found(self, client, session):
        """Should return 404 when jar does not exist."""
        # TODO: GET /api/jars/9999 → 404
        pass
