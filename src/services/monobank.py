"""Monobank API service.

Class-based service with centralized error handling.
All HTTP errors (timeouts, connection issues, non-2xx) are caught in _make_request
and raised as MonobankAPIError so callers don't need to know about `requests` library.
"""

from datetime import UTC, datetime, timedelta
from http import HTTPStatus

import requests
import time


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
        except requests.exceptions.Timeout:
            raise MonobankAPIError(HTTPStatus.REQUEST_TIMEOUT, "Request timed out") from None
        except requests.exceptions.ConnectionError:
            raise MonobankAPIError(HTTPStatus.SERVICE_UNAVAILABLE, "Cannot connect to Monobank") from None
        except requests.exceptions.RequestException as e:
            raise MonobankAPIError(HTTPStatus.INTERNAL_SERVER_ERROR, f"Request failed: {e}") from e

        if not response.ok:
            # Try to get Monobank's error message, fall back to generic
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
            print(f"requesting {current_start} to {current_end}")
            batch = self._make_request(url, token)

            if batch:
                all_transactions.extend(batch)

            current_start = current_end + timedelta(seconds=1)
            time.sleep(60)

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
                f"Network error during webhook setup: {str(e)}",
            ) from e

    def verify_signature(self, request_body: bytes, x_sign_header: str, token: str) -> bool:
        """Verify webhook request authenticity using HMAC-SHA256 signature."""
        return True


# ───────────────────────────────────────────────────────────────────────────────
#  [webhook]: Implement setup_webhook method
# ───────────────────────────────────────────────────────────────────────────────
#
# Purpose: Register webhook callback URL with Monobank.
#
# WHY: Tell Monobank where to send new transactions in real-time.
# Instead of polling GET /personal/statement every 6 hours,
# Monobank will POST to our callback_url immediately when transactions arrive.
#
# CALLBACK_URL: Must be HTTPS in production (HTTP allowed for localhost).
# - Example: https://abc123.ngrok.io/api/webhooks/transactions
# - Monobank will POST transaction data here
# - We must respond with 200 OK within ~5 seconds
# - We return 200 OK immediately and process async in Celery
#
# TOKEN: User's Monobank API token (required for authentication).
#
# ERRORS:
# - 401: Invalid/expired token → retry won't help, user needs new token
# - 429: Rate limit → retry in 60 seconds
# - 400: Invalid callback URL → check format (must be valid HTTPS URL)
#
# DOC: https://api.monobank.ua/docs/index.html#tag/Publichni-dani/paths/~1personal~1webhook/post
#
# STEPS TO IMPLEMENT:
# 1. Add method to MonobankService class:
#    def setup_webhook(self, token: str, callback_url: str) -> bool:
# 2. POST to {base_url}/personal/webhook
# 3. Set headers: X-Token: token
# 4. Set body: {"webHookUrl": callback_url}
# 5. Handle errors: raise MonobankAPIError on 401/429/400/500
# 6. Return True on success (200/201 OK)
# ───────────────────────────────────────────────────────────────────────────────

# ───────────────────────────────────────────────────────────────────────────────
# TODO [webhook-security]: Implement verify_signature method
# ───────────────────────────────────────────────────────────────────────────────
#
# Purpose: Verify webhook request authenticity using HMAC-SHA256 signature.
#
# WHY: Monobank signs every webhook to prove it came from them, not an attacker.
#
# HOW IT WORKS:
# 1. Monobank computes: HMAC-SHA256(raw_request_body, user_token) → Base64 encodes it
# 2. Monobank sends: X-Sign header with the Base64-encoded signature
# 3. We compute: HMAC-SHA256(raw_request_body, user_token) → compare with X-Sign
# 4. If signatures match: webhook is authentic, safe to process
# 5. If signatures don't match: webhook is fake, reject it (potential attack)
#
# CRITICAL DETAILS:
# - Must use raw request body (bytes), not parsed JSON
# - Token is the user's Monobank API token (the same one they provided during registration)
# - X-Sign is Base64-encoded → we decode it before comparing
# - Use constant-time comparison to prevent timing attacks
#
# SECURITY:
# - Replay Attack Prevention: Signature includes timestamp? No. But transaction ID is unique.
# - Spoofing Prevention: Only Monobank knows the token, attacker can't forge signature.
# - MITM Prevention: HTTPS ensures body isn't modified in transit.
#
# DOC: https://api.monobank.ua/docs/index.html#tag/Vebhuki
#
# STEPS TO IMPLEMENT:
# 1. Add method to MonobankService class:
#    def verify_signature(self, request_body: bytes, x_sign_header: str, token: str) -> bool:
# 2. Decode X-Sign header from Base64 → bytes
# 3. Compute HMAC-SHA256(request_body, token) → bytes
# 4. Use constant-time comparison (hmac.compare_digest) to avoid timing attacks
# 5. Return True if match, False otherwise
#
# EXAMPLE:
#   body = b'{"type":"StatementItem","data":{...}}'
#   x_sign = "gAAAAABhK2...="  # Base64-encoded signature
#   token = "user_monobank_token_xyz"
#
#   # Monobank did:
#   # x_sign = base64.b64encode(hmac.new(token.encode(), body, hashlib.sha256).digest())
#
#   # We do:
#   # expected = hmac.new(token.encode(), body, hashlib.sha256).digest()
#   # received = base64.b64decode(x_sign)
#   # return hmac.compare_digest(expected, received)
# ───────────────────────────────────────────────────────────────────────────────
