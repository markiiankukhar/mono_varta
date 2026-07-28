"""Tests for MonobankService (src/services/monobank.py).

Unit tests for the service layer — mock HTTP calls (requests.get)
to test URL construction, error handling, and rate limiting.
"""

from unittest.mock import Mock, patch

import pytest

from src.services.monobank_service import MonobankAPIError, MonobankService


class TestGetClientInfo:
    """Tests for MonobankService.get_client_info()."""

    @patch("src.services.monobank_service.requests.get")
    def test_returns_client_data_on_success(self, mock_get):
        """Should return parsed JSON with clientId, name, accounts, jars."""
        # Arrange: mock a real Monobank /personal/client-info response
        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "clientId": "3MSaMMtczs",
            "name": "Мазепа Іван",
            "webHookUrl": "https://example.com/some_random_data_for_security",
            "permissions": "psfj",
            "accounts": [
                {
                    "id": "kKGVoZuHWzqVoZuH",
                    "sendId": "uHWzqVoZuH",
                    "balance": 10000000,
                    "creditLimit": 10000000,
                    "type": "black",
                    "currencyCode": 980,
                    "cashbackType": "UAH",
                    "maskedPan": ["537541******1234"],
                    "iban": "UA733220010000026201234567890",
                }
            ],
            "jars": [
                {
                    "id": "kKGVoZuHWzqVoZuH",
                    "sendId": "uHWzqVoZuH",
                    "title": "На тепловізор",
                    "description": "На тепловізор",
                    "currencyCode": 980,
                    "balance": 1000000,
                    "goal": 10000000,
                }
            ],
        }
        mock_get.return_value = mock_response

        # Act
        service = MonobankService(base_url="http://mock-api", timeout=5, rate_limit=0)
        result = service.get_client_info("u3AulkpZFI1lIuGsik6vuPsVWqN7GoWs6o_MO2sdf301")

        # Assert: correct data returned
        assert result["clientId"] == "3MSaMMtczs"
        assert result["name"] == "Мазепа Іван"
        assert result["accounts"][0]["id"] == "kKGVoZuHWzqVoZuH"
        assert result["accounts"][0]["type"] == "black"
        assert result["accounts"][0]["currencyCode"] == 980
        assert result["accounts"][0]["iban"] == "UA733220010000026201234567890"
        assert result["jars"][0]["title"] == "На тепловізор"
        assert result["jars"][0]["goal"] == 10000000

        # Assert: request was made with correct URL and headers
        mock_get.assert_called_once_with(
            "http://mock-api/personal/client-info",
            headers={"X-Token": "u3AulkpZFI1lIuGsik6vuPsVWqN7GoWs6o_MO2sdf301"},
            timeout=5,
        )

    @patch("src.services.monobank_service.requests.get")
    def test_raises_error_on_invalid_token(self, mock_get):
        """Should raise MonobankAPIError(403) when token is rejected."""
        # Arrange: Monobank returns 403 with errorDescription
        mock_response = Mock()
        mock_response.ok = False
        mock_response.status_code = 403
        mock_response.json.return_value = {"errorDescription": "invalid token"}
        mock_get.return_value = mock_response

        # Act & Assert
        service = MonobankService(base_url="http://mock-api", timeout=5, rate_limit=0)

        with pytest.raises(MonobankAPIError) as exc_info:
            service.get_client_info("bad_token")

        assert exc_info.value.status_code == 403
        assert "invalid token" in exc_info.value.message

    @pytest.mark.skip(reason="Not implemented yet")
    def test_raises_error_on_timeout(self):
        """Should raise MonobankAPIError when request times out."""
        # TODO: Mock requests.get to raise requests.exceptions.Timeout
        # TODO: Assert MonobankAPIError raised with status_code=408
        pass


class TestGetStatements:
    """Tests for MonobankService.get_statements()."""

    @pytest.mark.skip(reason="Not implemented yet")
    def test_returns_transactions(self):
        """Should return list of transactions for a single 30-day chunk.

        Real response structure from /personal/statement/{account}/{from}/{to}:
        [
            {
                "id": "ZuHWzqkKGVo=",
                "time": 1554466347,
                "description": "Покупка щастя",
                "mcc": 7997,
                "originalMcc": 7997,
                "hold": false,
                "amount": -95000,
                "operationAmount": -95000,
                "currencyCode": 980,
                "commissionRate": 0,
                "cashbackAmount": 19000,
                "balance": 10050000,
                "comment": "За каву",
                "receiptId": "XXXX-XXXX-XXXX-XXXX",
                "invoiceId": "2103.в.27",
                "counterEdrpou": "3096889974",
                "counterIban": "UA898999980000355639201001404",
                "counterName": "ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ «ВОРОНА»"
            }
        ]
        """
        # TODO: Mock requests.get → 200 with transaction list above
        # TODO: Call with a 10-day range, assert single API call made
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_fetches_multiple_chunks(self):
        """Should make multiple API calls for date ranges > 30 days."""
        # TODO: Mock requests.get, call with 90-day range
        # TODO: Assert 3 API calls made (3 × 30 days)
        pass

    @pytest.mark.skip(reason="Not implemented yet")
    def test_respects_rate_limit(self):
        """Should sleep between chunk requests (Monobank limit: 1 req per 60s)."""
        # TODO: Mock time.sleep and requests.get
        # TODO: Assert time.sleep called with rate_limit value between chunks
        pass
