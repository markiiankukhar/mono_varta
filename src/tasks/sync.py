"""Monobank synchronization tasks."""

import timeґ
from datetime import datetime, timedelta, timezone
from celery import shared_task
import requests

from src.database import db
from src.models.account import Account
from src.models.jar import Jar
from src.models.user import User
from src.models.transaction import Transaction

@shared_task(name="sync.health_check")
def health_check():
    """Simple task to verify Celery is working."""
    print("[health_check] Celery is alive and processing tasks!")
    return "ok"


# TODO [CELERY]: Implement sync_user_accounts task.
#
# @shared_task(name="sync.sync_user_accounts")
# def sync_user_accounts(user_id):
#     """
#     Fetch and update accounts + jars for a user from Monobank API.
#
#     Triggered from: POST /api/users (after user registration)
#
#     Steps:
#         1. Load user from DB by user_id
#         2. Call Monobank GET /personal/client-info with user's token
#         3. Parse response → extract accounts[] and jars[]
#         4. Upsert accounts into DB (create new, update existing)
#         5. Upsert jars into DB
#         6. Trigger sync_transactions.delay() for each account
#
#     Example Monobank response (client-info):
#         {
#             "clientId": "abc123",
#             "name": "Іван Петренко",
#             "accounts": [
#                 {"id": "xJ7...", "type": "black", "balance": 150000, "currencyCode": 980},
#             ],
#             "jars": [
#                 {"id": "jar1", "title": "На відпустку", "balance": 50000, "goal": 200000},
#             ]
#         }
#     """
#     from src.database import db
#     from src.models.user import User
#
#     user = db.session.get(User, user_id)
#     if not user:
#         print(f"[sync_user_accounts] User {user_id} not found, skipping.")
#         return
#
#     # TODO: Use MonobankService or requests to call API
#     # response = requests.get(
#     #     "https://api.monobank.ua/personal/client-info",
#     #     headers={"X-Token": user.monobank_token},
#     #     timeout=30,
#     # )
#     # data = response.json()
#     #
#     # for account_data in data["accounts"]:
#     #     # upsert logic...
#     #
#     # db.session.commit()



@shared_task(bind=True, name="sync.sync_user_accounts", autoretry_for=(requests.exceptions.HTTPError,), retry_backoff=60, max_retries=3)
def sync_user_accounts(self, user_id):
    """
    Fetch and update accounts + jars for a user from Monobank API.
    Triggered from: POST /api/users (after user registration)
    """
    # Load user from DB by user_id
    user = db.session.get(User, user_id)
    if not user:
        print(f"[sync_user_accounts] User {user_id} not found, skipping.")
        return

    # Call Monobank GET /personal/client-info
    url = "https://api.monobank.ua/personal/client-info"
    headers = {"X-Token": user.monobank_token}

    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.HTTPError as e:
        # Обробка Rate Limit (429) — повтор через 60 секунд
        if e.response is not None and e.response.status_code == 429:
            print(f"[sync_user_accounts] Rate limit hit for user {user_id}. Retrying in 60s...")
            raise self.retry(exc=e, countdown=60)
        raise

    # Оновлюємо ім'я користувача, якщо отримали з Monobank
    if data.get("name"):
        user.name = data["name"]

    saved_accounts = []

    #  Parse response -> Upsert accounts into DB
    for acc_data in data.get("accounts", []):
        account_id_str = acc_data["id"]

        account = db.session.query(Account).filter_by(
            user_id=user.id,
            account_id=account_id_str
        ).first()
        #account = next((a for a in user.accounts if a.account_id == account_id_str), None)
        if not account:
            account = Account(
                user_id=user.id,
                account_id=account_id_str,
            )
            db.session.add(account)

        # Оновлюємо поля (upsert)
        account.type = acc_data.get("type")
        account.balance = acc_data.get("balance", 0)
        account.currency_code = acc_data.get("currencyCode")
        account.iban = acc_data.get("iban")
        account.masked_pan = acc_data.get("maskedPan", [])

        saved_accounts.append(account)

    # 5. Upsert jars into DB
    for jar_data in data.get("jars", []):
        jar_id_str = jar_data["id"]

        jar = db.session.query(Jar).filter_by(
            user_id=user.id,
            jar_id=jar_id_str
        ).first()
        #jar = next((j for j in user.jars if j.jar_id == jar_id_str), None)

        if not jar:
            jar = Jar(
                user_id=user.id,
                jar_id=jar_id_str,
            )
            db.session.add(jar)

        jar.title = jar_data.get("title")
        jar.balance = jar_data.get("balance", 0)
        jar.goal = jar_data.get("goal")
        jar.currency_code = jar_data.get("currencyCode")

    # Зберігаємо акаунти та банки в БД, щоб отримати їхні первинні ключі (account.id)
    db.session.commit()

    # Trigger sync_transactions.delay() for each saved account
    from src.tasks.sync import sync_transactions

    for account in saved_accounts:
        sync_transactions.delay(account.id)

    print(f"[sync_user_accounts] Successfully synced accounts & jars for user {user_id}.")

# TODO [CELERY]: Implement sync_transactions task.
# This is the main task to move from src/routes/user.py (the synchronous fetch loop).
# Use db.session.bulk_insert_mappings(Transaction, [...]) for inserting hundreds of rows.
#
# @shared_task(bind=True, name="sync.sync_transactions", max_retries=3)
# def sync_transactions(self, account_id):
#     """
#     Fetch recent transactions for an account from Monobank.
#
#     Triggered from:
#         - POST /api/users route (after accounts are saved)
#         - Celery Beat schedule (periodic, e.g., every 6 hours)
#
#     Steps:
#         1. Load account from DB
#         2. Determine date range: account.last_sync_time → now
#         3. Handle 31-day limit (Monobank max per request)
#         4. Call GET /personal/statement/{account_id}/{from}/{to}
#         5. Upsert transactions (deduplicate by transaction_id)
#         6. Update account.last_sync_time
#
#     Monobank constraints:
#         - Max 31 days per request
#         - Rate limit: 1 request per 60 seconds
#         - If span > 31 days, batch into multiple requests with delays
#
#     Example — auto-retry on rate limit:
#         @shared_task(bind=True, max_retries=3)
#         def sync_transactions(self, account_id):
#             try:
#                 response = requests.get(...)
#                 response.raise_for_status()
#             except requests.exceptions.HTTPError as e:
#                 if e.response.status_code == 429:
#                     # Rate limited — retry after 60 seconds
#                     raise self.retry(exc=e, countdown=60)
#                 raise
#
#     Example Monobank response (statement):
#         [
#             {
#                 "id": "ZuHWzqkKGVo=",
#                 "time": 1554848214,
#                 "description": "Кафе Мрія",
#                 "mcc": 5812,
#                 "amount": -9500,
#                 "currencyCode": 980,
#                 "balance": 150000,
#                 "hold": false,
#                 "cashbackAmount": 95
#             },
#         ]
#     """
#     from datetime import datetime, timedelta, timezone
#
#     from src.database import db
#     from src.models.account import Account
#
#     account = db.session.get(Account, account_id)
#     if not account:
#         print(f"[sync_transactions] Account {account_id} not found, skipping.")
#         return
#
#     # Determine date range
#     # date_to = int(datetime.now(tz=timezone.utc).timestamp())
#     # date_from = int((account.last_sync_time or datetime.now(tz=timezone.utc) - timedelta(days=30)).timestamp())
#     #
#     # response = requests.get(
#     #     f"https://api.monobank.ua/personal/statement/{account.account_id}/{date_from}/{date_to}",
#     #     headers={"X-Token": account.user.monobank_token},
#     #     timeout=30,
#     # )
#     # response.raise_for_status()
#     # transactions = response.json()
#     #
#     # # Bulk insert for performance (instead of db.session.add() in a loop)
#     # mappings = [
#     #     {
#     #         "account_id": account.id,
#     #         "transaction_id": tx["id"],
#     #         "transaction_time": datetime.fromtimestamp(tx["time"], tz=timezone.utc),
#     #         "description": tx.get("description"),
#     #         "amount": tx["amount"],
#     #         "currency_code": tx["currencyCode"],
#     #         "balance": tx["balance"],
#     #         "mcc": tx.get("mcc"),
#     #         "hold": tx.get("hold", False),
#     #     }
#     #     for tx in transactions
#     # ]
#     # db.session.bulk_insert_mappings(Transaction, mappings)
#     #
#     # account.last_sync_time = datetime.now(tz=timezone.utc)
#     # db.session.commit()


@shared_task(bind=True, name="sync.sync_transactions", autoretry_for=(requests.exceptions.HTTPError,), retry_backoff=60, max_retries=3,)
def sync_transactions(self, account_id):
    """
    Fetch recent transactions for an account from Monobank.

    Triggered from:
        - POST /api/users route (after accounts are saved)
        - Celery Beat schedule (periodic, e.g., every 6 hours)
    """
    account = db.session.get(Account, account_id)
    if not account:
        print(f"[sync_transactions] Account {account_id} not found, skipping.")
        return

    now = datetime.now(tz=timezone.utc)

    # 1. Determine date range (account.last_sync_time -> now)
    # Якщо оновлення перше — беремо період за останні 30 днів
    start_time = account.last_sync_time or (now - timedelta(days=30))
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=timezone.utc)

    current_from = int(start_time.timestamp())
    target_to = int(now.timestamp())

    # Пропускаємо, якщо проміжок часу менший за 5 секунд
    if target_to - current_from < 5:
        print(f"[sync_transactions] Account {account_id} is up-to-date.")
        return

    # Monobank constraint: max 31 days per request (31 * 86400 seconds)
    max_chunk_seconds = 31 * 24 * 3600
    token = account.user.monobank_token

    # Отримуємо всі існуючі transaction_id для цього акаунта для дедуплікації
    existing_tx_ids = set(
        tx_id for (tx_id,) in db.session.query(Transaction.transaction_id)
        .filter(Transaction.account_id == account.id)
        .all()
    )

    # 2. Iterate through period using 31-day chunks
    while current_from < target_to:
        current_to = min(current_from + max_chunk_seconds, target_to)

        url = f"https://api.monobank.ua/personal/statement/{account.account_id}/{current_from}/{current_to}"
        headers = {"X-Token": token}

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            transactions = response.json()
        except requests.exceptions.HTTPError as e:
            # Handle rate limit (1 request per 60s)
            if e.response is not None and e.response.status_code == 429:
                print(f"[sync_transactions] Rate limit hit for account {account_id}. Retrying in 60s...")
                raise self.retry(exc=e, countdown=60)
            raise

        # 3. Process transactions & deduplicate
        if transactions:
            mappings = []
            for tx in transactions:
                tx_id = tx["id"]
                if tx_id not in existing_tx_ids:
                    mappings.append({
                        "account_id": account.id,
                        "transaction_id": tx_id,
                        "transaction_time": datetime.fromtimestamp(tx["time"], tz=timezone.utc),
                        "description": tx.get("description"),
                        "amount": tx["amount"],
                        "currency_code": tx["currencyCode"],
                        "balance": tx["balance"],
                        "mcc": tx.get("mcc"),
                        "hold": tx.get("hold", False),
                    })
                    # Додаємо у set, щоб уникнути дублів всередині однієї пачки
                    existing_tx_ids.add(tx_id)

            # 4. Perform bulk insert
            if mappings:
                db.session.bulk_insert_mappings(Transaction, mappings)

        current_from = current_to

        # Пауза 60 секунд між запитами, якщо лишилися ще чанки (дотримання Rate Limit)
        if current_from < target_to:
            time.sleep(60)

    # 5. Update account.last_sync_time and save changes
    account.last_sync_time = now
    db.session.commit()
    print(f"[sync_transactions] Successfully synced account {account_id}.")