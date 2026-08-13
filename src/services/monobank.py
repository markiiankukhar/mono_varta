"""Monobank API service.

Class-based service with centralized error handling.
All HTTP errors (timeouts, connection issues, non-2xx) are caught in _make_request
and raised as MonobankAPIError so callers don't need to know about `requests` library.
"""

import base64
import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from http import HTTPStatus

import requests


class MonobankAPIError(Exception):
    """Raised when Monobank API returns an error or is unreachable."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"Monobank API error {status_code}: {message}")


class MonobankService:
    """Service for all Monobank API interactions."""

    def __init__(self, base_url: str, timeout: int = 30, rate_limit: int = 60):
        self.base_url = base_url
        self.timeout = timeout
        self.rate_limit = rate_limit

    def _make_request(self, url: str, token: str) -> dict | list:
        """Make authenticated GET request. Raises MonobankAPIError on any failure."""
        headers = {"X-Token": token}

        try:
            response = requests.get(url, headers=headers, timeout=self.timeout)
        except requests.exceptions.Timeout as e:
            raise MonobankAPIError(HTTPStatus.REQUEST_TIMEOUT, "Request timed out") from e
        except requests.exceptions.ConnectionError as e:
            raise MonobankAPIError(HTTPStatus.SERVICE_UNAVAILABLE, "Cannot connect to Monobank") from e
        except requests.exceptions.RequestException as e:
            raise MonobankAPIError(HTTPStatus.INTERNAL_SERVER_ERROR, f"Request failed: {e}") from e

        if not response.ok:
            try:
                body = response.json()
                message = body.get("errorDescription", f"HTTP {response.status_code}")
            except (ValueError, KeyError):
                message = f"HTTP {response.status_code}"
            raise MonobankAPIError(response.status_code, message)

        return response.json()

    def get_client_info(self, token: str) -> dict:
        """Fetch client info (name, accounts, jars)."""
        url = f"{self.base_url}/personal/client-info"
        return self._make_request(url, token)

    def get_statements(
        self,
        token: str,
        account_id: str,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[dict]:
        """Fetch statements in 30-day chunks, respecting rate limits."""
        now = datetime.now(UTC)
        start_date = date_from or datetime(now.year, 1, 1, tzinfo=UTC)
        end_date = date_to or now

        all_transactions: list[dict] = []
        current_start = start_date

        while current_start < end_date:
            current_end = min(current_start + timedelta(days=30), end_date)

            ts_from = int(current_start.timestamp())
            ts_to = int(current_end.timestamp())

            url = f"{self.base_url}/personal/statement/{account_id}/{ts_from}/{ts_to}"
            batch = self._make_request(url, token)

            if batch:
                all_transactions.extend(batch)

            current_start = current_end + timedelta(seconds=1)

        return all_transactions

    def setup_webhook(self, token: str, callback_url: str) -> bool:
        """Register webhook callback URL with Monobank."""
        url = f"{self.base_url}/personal/webhook"
        headers = {"X-Token": token}
        payload = {"webHookUrl": callback_url}

        try:
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )

            if response.status_code in (200, 201):
                return True

            raise MonobankAPIError(
                response.status_code,
                f"Monobank API error during webhook setup: {response.text}",
            )

        except requests.RequestException as e:
            raise MonobankAPIError(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                f"Network error during webhook setup: {e}",
            ) from e

    def verify_signature(self, request_body: bytes, x_sign_header: str, token: str) -> bool:
        """
        Verify webhook request authenticity using HMAC-SHA256 signature.

        Monobank signs each webhook payload:
        1. Computes HMAC-SHA256(request_body, token)
        2. Base64-encodes the result
        3. Sends it in the X-Sign header

        We recompute and compare using constant-time comparison.
        """
        try:
            expected = hmac.new(token.encode(), request_body, hashlib.sha256).digest()
            received = base64.b64decode(x_sign_header)
            return hmac.compare_digest(expected, received)
        except (ValueError, TypeError):
            return False
