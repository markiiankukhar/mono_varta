import time
from datetime import datetime, timedelta, timezone
import requests

MONOBANK_BASE_URL = "https://api.monobank.ua"
MAX_RANGE_SECONDS = 2682000  # 31 days + 1 hour, Monobank hard limit
RATE_LIMIT_SECONDS = 1      # max 1 request per 60 seconds

def fetch_statement(token: str, account: str, date_from: datetime, date_to: datetime) -> list[dict]:
    """Fetch a single statement batch from Monobank (max 31 days + 1h range)."""
    url = f"{MONOBANK_BASE_URL}/personal/statement/{account}/0/1"
    # TODO: set end and start of may
    headers = {"X-Token": token}
    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()