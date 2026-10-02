"""Tests for MonobankService (src/services/monobank_service.py).

Unit tests for the service layer — mock HTTP calls (requests.get)
to test URL construction, error handling, and rate limiting.
"""

from unittest.mock import Mock, patch
from datetime import datetime, UTC, timedelta
import requests

import pytest

from src.services.monobank_service import MonobankAPIError, MonobankService


class TestGetClientInfo:
    """Tests for MonobankService.get_client_info()."""

    @patch("src.services.monobank_service.requests.get")
    def test_returns_client_data_on_success(self, mock_get):
        """Should return parsed JSON with clientId, name, accounts, jars."""
        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "clientId": "3MSaMMtczs",
            "name": "Мазепа Іван",
            "webHookUrl": "https://example.com/webhook",
            "permissions": "psfj",
            "accounts": [
                {
                    "id": "kKGVoZuHWzqVoZuH",
                    "balance": 10000000,
                    "type": "black",
                    "currencyCode": 980,
                    "iban": "UA733220010000026201234567890",
                }
            ],
            "jars": [
                {
                    "id": "jar_1",
                    "title": "На тепловізор",
                    "goal": 10000000,
                }
            ],
        }
        mock_get.return_value = mock_response

        service = MonobankService(base_url="http://mock-api", timeout=5, rate_limit=60)
        result = service.get_client_info("u3AulkpZFI1lIuGsik6vuPsVWqN7GoWs6o_MO2sdf301")

        assert result["clientId"] == "3MSaMMtczs"
        assert result["name"] == "Мазепа Іван"
        assert result["accounts"][0]["id"] == "kKGVoZuHWzqVoZuH"
        assert result["jars"][0]["title"] == "На тепловізор"

        mock_get.assert_called_once_with(
            "http://mock-api/personal/client-info",
            headers={"X-Token": "u3AulkpZFI1lIuGsik6vuPsVWqN7GoWs6o_MO2sdf301"},
            timeout=5,
        )

    @patch("src.services.monobank_service.requests.get")
    def test_raises_error_on_invalid_token(self, mock_get):
        """Should raise MonobankAPIError(403) when token is rejected."""
        mock_response = Mock()
        mock_response.ok = False
        mock_response.status_code = 403
        mock_response.json.return_value = {"errorDescription": "invalid token"}
        mock_get.return_value = mock_response

        service = MonobankService(base_url="http://mock-api", timeout=5, rate_limit=60)

        with pytest.raises(MonobankAPIError) as exc_info:
            service.get_client_info("bad_token")

        assert exc_info.value.status_code == 403
        assert "invalid token" in exc_info.value.message

    @patch("src.services.monobank_service.requests.get")
    def test_raises_error_on_timeout(self, mock_get):
        """Should raise MonobankAPIError when request times out."""
        # Імітуємо помилку таймауту від бібліотеки requests
        mock_get.side_effect = requests.exceptions.Timeout("Connection timed out")

        service = MonobankService(base_url="http://mock-api", timeout=5, rate_limit=60)

        with pytest.raises(MonobankAPIError) as exc_info:
            service.get_client_info("some_token")

        # 408 - REQUEST_TIMEOUT
        assert exc_info.value.status_code == 408
        assert "timed out" in exc_info.value.message


class TestGetStatements:
    """Tests for MonobankService.get_statements()."""

    @patch("src.services.monobank_service.time.sleep")
    @patch("src.services.monobank_service.requests.get")
    def test_returns_transactions(self, mock_get, mock_sleep):
        """Should return list of transactions for a single chunk (< 30 days)."""
        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = [
            {
                "id": "ZuHWzqkKGVo=",
                "amount": -95000,
                "description": "Покупка щастя"
            }
        ]
        mock_get.return_value = mock_response

        service = MonobankService(base_url="http://mock-api", timeout=5, rate_limit=60)

        # Діапазон 10 днів
        date_from = datetime(2026, 1, 1, tzinfo=UTC)
        date_to = datetime(2026, 1, 10, tzinfo=UTC)

        result = service.get_statements("token123", "acc_1", date_from, date_to)

        # Перевірка: запит виконався 1 раз
        assert mock_get.call_count == 1
        assert len(result) == 1
        assert result[0]["id"] == "ZuHWzqkKGVo="
        assert result[0]["amount"] == -95000

    @patch("src.services.monobank_service.time.sleep")
    @patch("src.services.monobank_service.requests.get")
    def test_fetches_multiple_chunks_and_respects_rate_limit(self, mock_get, mock_sleep):
        """Should make multiple API calls and sleep for date ranges > 30 days."""
        mock_response = Mock()
        mock_response.ok = True
        # Кожен виклик повертатиме по одній транзакції
        mock_response.json.return_value = [{"id": "tx_mocked", "amount": 1000}]
        mock_get.return_value = mock_response

        service = MonobankService(base_url="http://mock-api", timeout=5, rate_limit=60)

        # Діапазон ~70 днів (має розбитися на 3 чанки: 30, 30, 10 днів)
        date_from = datetime(2026, 1, 1, tzinfo=UTC)
        date_to = date_from + timedelta(days=70)

        result = service.get_statements("token123", "acc_1", date_from, date_to)

        # Перевірка розбиття на чанки
        assert mock_get.call_count == 3
        # Кожен чанк додав по 1 транзакції до фінального списку
        assert len(result) == 3

        # Перевірка лімітів: time.sleep(60) мав бути викликаний після кожного з 3 чанків
        assert mock_sleep.call_count == 3
        mock_sleep.assert_called_with(60)