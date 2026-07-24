import time
from datetime import datetime, timedelta
import requests

MONOBANK_BASE_URL = "https://api.monobank.ua"
MAX_RANGE_SECONDS = 2682000  # 31 days + 1 hour, Monobank hard limit
RATE_LIMIT_SECONDS = 60  # max 1 request per 60 seconds


def fetch_statement(token: str, account: str, date_from: datetime = None, date_to: datetime = None) -> list[dict]:
    """Fetch statements from Monobank from the beginning of the year up to NOW."""
    now = datetime.now()
    # Початок: 1 січня поточного року (00:00:00)
    start_date = date_from or datetime(now.year, 1, 1, 0, 0, 0)
    # Кінець: Момент запуску програми (зараз)
    end_date = date_to or now

    all_transactions = []
    current_start = start_date

    # Проходимо від 1 січня до моменту запуску інтервалами по 30 днів
    while current_start < end_date:
        current_end = min(current_start + timedelta(days=30), end_date)

        ts_from = int(current_start.timestamp())
        ts_to = int(current_end.timestamp())

        url = f"{MONOBANK_BASE_URL}/personal/statement/{account}/{ts_from}/{ts_to}"
        headers = {"X-Token": token}

        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        batch = response.json()
        if batch:
            all_transactions.extend(batch)

        # Переходимо до наступного інтервалу
        current_start = current_end + timedelta(seconds=1)

        # Робимо паузу тільки якщо попереду є ще один запит
        if current_start < end_date:
            time.sleep(RATE_LIMIT_SECONDS)

    return all_transactions

def fetch_client_info(token):
    url = "https://api.monobank.ua/personal/client-info"
    header = {"X-Token": token}

    response = requests.get(url, headers=header)

    return response.json()