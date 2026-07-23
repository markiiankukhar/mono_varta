import time
from datetime import datetime, timedelta, timezone
import requests

MONOBANK_BASE_URL = "https://api.monobank.ua"
MAX_RANGE_SECONDS = 2682000  # 31 days + 1 hour, Monobank hard limit
RATE_LIMIT_SECONDS = 1      # max 1 request per 60 seconds

def fetch_statement(token: str, account: str, date_from: datetime = None, date_to: datetime = None) -> list[dict]:
    """Fetch a single statement batch from Monobank (max 31 days + 1h range)."""

    start = datetime(2026, 5, 1, 0, 0, 0)
    end = datetime(2026, 5, 31, 23, 59, 59)

    ts_from = int(start.timestamp())
    ts_to = int(end.timestamp())

    url = f"{MONOBANK_BASE_URL}/personal/statement/{account}/{ts_from}/{ts_to}"

    headers = {"X-Token": token}
    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()


def fetch_client_info(token):
    url = "https://api.monobank.ua/personal/client-info"
    header = {"X-Token": token}

    response = requests.get(url, headers=header)

    return response.json()