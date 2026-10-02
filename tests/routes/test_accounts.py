"""Tests for account and transaction API endpoints."""

import pytest
from datetime import datetime, timezone, timedelta

from tests.factories import AccountFactory, JarFactory, TransactionFactory, UserFactory


class TestGetAccount:
    """Tests for GET /api/accounts/{account_id} endpoint."""

    def test_get_account_returns_details(self, client, session):
        """Should return account data (balance, currency, IBAN, type)."""
        account = AccountFactory(
            account_id="UA_BLACK_12345",
            balance=150000,
            currency_code=980,
            type="black"
        )

        response = client.get(f"/api/accounts/{account.account_id}")

        assert response.status_code == 200
        json_resp = response.get_json()

        # Дістаємо дані з обгортки "data"
        acc_data = json_resp["data"]["account"]

        assert acc_data["id"] == account.id
        assert acc_data["account_id"] == "UA_BLACK_12345"
        assert acc_data["balance"] == 150000
        assert acc_data["currency_code"] == 980
        assert acc_data["type"] == "black"

    def test_get_account_not_found(self, client, session):
        """Should return 404 when account does not exist."""
        response = client.get("/api/accounts/NON_EXISTENT_ID")

        assert response.status_code == 404
        # Код помилки лежить всередині обгортки "error"
        assert response.get_json()["error"]["code"] == "NOT_FOUND"


class TestGetAccountTransactions:
    """Tests for GET /api/accounts/{account_id}/transactions endpoint."""

    def test_list_transactions(self, client, session):
        """Should return paginated transactions for the account."""
        account = AccountFactory(account_id="UA_TX_123")

        for i in range(7):
            TransactionFactory(
                account=account,
                transaction_id=f"tx_{i}",
                transaction_time=datetime.now(timezone.utc) - timedelta(days=i)
            )

        response = client.get(f"/api/accounts/{account.account_id}/transactions?limit=5&offset=0")

        assert response.status_code == 200

        # Дістаємо payload з обгортки "data"
        payload = response.get_json()["data"]

        assert payload["account_id"] == account.account_id
        assert payload["limit"] == 5
        assert payload["offset"] == 0
        assert len(payload["transactions"]) == 5

    def test_filter_by_mcc_and_date(self, client, session):
        """Should filter transactions by MCC code and date range."""
        account = AccountFactory(account_id="UA_FILTER_123")
        now = datetime.now(timezone.utc)

        TransactionFactory(account=account, mcc=5411, transaction_time=now)
        TransactionFactory(account=account, mcc=5812, transaction_time=now)
        old_time = now - timedelta(days=10)
        TransactionFactory(account=account, mcc=5411, transaction_time=old_time)

        date_from = (now - timedelta(days=1)).isoformat()
        date_to = (now + timedelta(days=1)).isoformat()

        url = f"/api/accounts/{account.account_id}/transactions?mcc=5411&date_from={date_from}&date_to={date_to}"
        response = client.get(url)

        assert response.status_code == 200
        payload = response.get_json()["data"]
        transactions = payload["transactions"]

        assert len(transactions) == 1
        assert transactions[0]["mcc"] == 5411


class TestGetJar:
    """Tests for GET /api/jars/{jar_id} endpoint."""

    def test_get_jar_returns_details(self, client, session):
        """Should return jar data (title, balance, goal)."""
        user = UserFactory(first_name="Степан", last_name="Бандера")
        jar = JarFactory(
            user=user,
            jar_id="JAR_999",
            title="На дрони",
            balance=50000,
            goal=100000,
            currency_code=980
        )

        response = client.get(f"/api/jars/{jar.jar_id}")

        assert response.status_code == 200
        json_resp = response.get_json()

        # Дістаємо дані з обгортки "data"
        jar_data = json_resp["data"]["jar"]

        assert jar_data["jar_id"] == "JAR_999"
        assert jar_data["title"] == "На дрони"
        assert jar_data["balance"] == 50000
        assert jar_data["goal"] == 100000
        assert jar_data["progress_percent"] == 50.0
        assert jar_data["left_to_gather"] == 50000
        assert jar_data["owner"]["first_name"] == "Степан"
        assert jar_data["owner"]["last_name"] == "Бандера"

    def test_get_jar_not_found(self, client, session):
        """Should return 404 when jar does not exist."""
        response = client.get("/api/jars/NON_EXISTENT_JAR")

        assert response.status_code == 404
        assert response.get_json()["error"]["code"] == "NOT_FOUND"