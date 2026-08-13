"""Monobank synchronization tasks."""
import logging
import time
from datetime import datetime, timedelta, timezone
from celery import shared_task
import requests

from src.database import db
from src.models.account import Account
from src.models.jar import Jar
from src.models.user import User
from src.models.transaction import Transaction

from sqlalchemy.exc import IntegrityError

from src import celery


@shared_task(name="sync.health_check")
def health_check():
    """Simple task to verify Celery is working."""
    print("[health_check] Celery is alive and processing tasks!")
    return "ok"


@shared_task(bind=True, name="sync.sync_user_accounts", autoretry_for=(requests.exceptions.HTTPError,))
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

    # TODO [small-fix]: You have already implemented the following functionality in monobank service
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

    # TODO [small-fix]: user doesn't have name column
    if data.get("name"):
        user.name = data["name"]

    saved_accounts = []

    # TODO [small-fix]: use merge instead of current logic:
    # account = Account(
    #     user_id=user.id,
    #     account_id=acc_data["id"],
    #     type=acc_data.get("type"),
    #     balance=acc_data.get("balance", 0),
    #     currency_code=acc_data.get("currencyCode"),
    #     iban=acc_data.get("iban"),
    #     masked_pan=acc_data.get("maskedPan", []),
    # )
    # # merge: if unique constraint exists, update; else insert
    # db.session.merge(account)
    for acc_data in data.get("accounts", []):
        account_id_str = acc_data["id"]

        account = db.session.query(Account).filter_by(
            user_id=user.id,
            account_id=account_id_str
        ).first()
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

    for account in saved_accounts:
        sync_transactions.delay(account.id)

    print(f"[sync_user_accounts] Successfully synced accounts & jars for user {user_id}.")


# TODO [small-fix]: discover which error should be in autoretry
@shared_task(bind=True, name="sync.sync_transactions", autoretry_for=(requests.exceptions.HTTPError,))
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

    # TODO [small-fix]: let's sync from beggining of 2026 year in case of first sync
    start_time = account.last_sync_time or (now - timedelta(days=30))
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=timezone.utc)

    current_from = int(start_time.timestamp())
    target_to = int(now.timestamp())

    # TODO [small-fix]: the value should be equal to period run
    if target_to - current_from < 5:
        print(f"[sync_transactions] Account {account_id} is up-to-date.")
        return

    # Monobank constraint: max 31 days per request (31 * 86400 seconds)
    max_chunk_seconds = 31 * 24 * 3600
    token = account.user.monobank_token

    # TODO [small-fix]: what if we have 1 milion transactions?
    # it's better to use bulk merge
    existing_tx_ids = set(
        tx_id for (tx_id,) in db.session.query(Transaction.transaction_id)
        .filter(Transaction.account_id == account.id)
        .all()
    )

    # 2. Iterate through period using 31-day chunks
    while current_from < target_to:
        current_to = min(current_from + max_chunk_seconds, target_to)

        # TODO [small-fix]: reuse exisiting logic in monobank service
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


# ───────────────────────────────────────────────────────────────────────────────
# TODO [webhook]: Implement store_monobank_transaction(account_id, tx_data) task
# ───────────────────────────────────────────────────────────────────────────────
# Implement this fucntion in separate file
# Purpose: Process a single transaction received via webhook (called from webhook endpoint)
#
# WHY ASYNC PROCESSING:
# Webhooks must return 200 OK within ~5 seconds, or Monobank retries them.
# We can't do DB operations or complex logic in the webhook endpoint (too slow).
# Instead:
# 1. Webhook endpoint validates signature and returns 200 OK immediately
# 2. Queue transaction processing in Celery task
# 3. Task runs asynchronously, processes transaction slowly if needed
#
# WEBHOOK RETRY BEHAVIOR:
# Monobank will retry webhook if we don't respond with 200 OK.
# This means we MUST handle duplicates (same tx_id received multiple times).
# Solutions:
# - Check if transaction_id already exists before inserting
# - Use database-level unique constraint on transaction_id (prevents DB corruption)
# - Both: query first (fast), then rely on constraint as safety net
#
# MONOBANK DELIVERY GUARANTEES:
# - "At least once" delivery: transaction may arrive multiple times
# - NOT in order: transactions 1, 3, 2 may arrive out of order
# - NOT guaranteed timing: transaction may arrive with 1-60s delay
# So we must:
# 1. Handle duplicates (idempotent)
# 2. Not assume ordering
# 3. Be prepared for old transactions arriving late
#
# ACCOUNT BALANCE UPDATE:
# Webhook transaction includes account balance AFTER the transaction.
# We should update account.balance even if transaction already exists:
# - First webhook: tx = -100, balance = 900. We create tx, set balance = 900.
# - Second webhook (retry): same tx. We skip creating tx, but still update balance = 900.
# This keeps balance fresh, even if we're deduplicating transactions.
#
# TRANSACTION_ID UNIQUENESS:
# Monobank's transaction_id is unique per account per bank-processing.
# Multiple webhooks for same tx should have same transaction_id.
# So: SELECT * FROM transactions WHERE account_id=X AND transaction_id=Y
#
# RACE CONDITIONS:
# Multiple webhooks can arrive simultaneously (parallel processing by Celery).
# - Worker 1: checks tx doesn't exist, starts insert
# - Worker 2: checks tx doesn't exist, starts insert
# - Both insert same transaction → DB error? No, if constraint unique(account_id, transaction_id).
# Solution: Use UNIQUE constraint + handle IntegrityError gracefully
#
# Steps to implement:
#   1. Get account by account_id
#   2. If account not found: log error and return (transaction orphaned, can't process)
#   3. Extract tx_id from tx_data: tx_id = tx_data.get("id")
#   4. Check if transaction already exists:
#       - existing = db.session.query(Transaction).filter_by(
#           account_id=account.id,
#           transaction_id=tx_id
#         ).first()
#   5. If transaction exists: skip creating, but UPDATE balance and return (idempotency)
#   6. If transaction doesn't exist: create new Transaction object
#       - account_id: account.id
#       - transaction_id: tx_data["id"]
#       - transaction_time: datetime.fromtimestamp(tx_data["time"], tz=timezone.utc)
#       - description: tx_data.get("description")
#       - amount: tx_data["amount"]
#       - currency_code: tx_data["currencyCode"]
#       - balance: tx_data["balance"]
#       - mcc: tx_data.get("mcc")
#       - hold: tx_data.get("hold", False)
#   7. Update account.balance = tx_data["balance"] (always keep fresh)
#   8. Update account.last_sync_time = datetime.now(tz=timezone.utc) (transaction just arrived)
#   9. Try to commit:
#       - If success: log "[process_webhook_transaction] Processed tx {tx_id} for account {account_id}"
#       - If IntegrityError (duplicate): log warning, rollback, treat as idempotent (already processed)
#   10. Handle errors:
#       - Log all errors with context (account_id, tx_id, error message)
#       - Don't re-raise (task already processed, even if error during save)
#
# PERFORMANCE NOTES:
# - One webhook = one transaction = one task
# - Task should be fast (<1s) unless DB is slow
# - If processing falls behind: check Celery worker is running and not overloaded
# ───────────────────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)


@celery.task
def process_webhook_transaction(monobank_account_id: str, tx_data: dict):
    """
    Обробляє одну транзакцію, отриману через Monobank webhook.
    Виконується асинхронно через Celery.
    """
    tx_id = tx_data.get("id")

    try:
        # 1. Шукаємо акаунт у БД за строковим ідентифікатором Монобанку (account_id)
        account = db.session.query(Account).filter_by(account_id=monobank_account_id).first()

        # 2. Якщо акаунт не знайдено — логуємо та завершуємо
        if not account:
            logger.error(f"[process_webhook_transaction] Account {monobank_account_id} not found for tx {tx_id}")
            return

        # 3. Перевіряємо, чи транзакція вже існує (ідемпотентність)
        existing_tx = db.session.query(Transaction).filter_by(
            account_id=account.id,
            transaction_id=tx_id
        ).first()

        # 4. Якщо існує — оновлюємо тільки баланс
        if existing_tx:
            logger.info(f"[process_webhook_transaction] Tx {tx_id} already exists. Updating balance only.")
            account.balance = tx_data.get("balance", account.balance)
            account.last_sync_time = datetime.now(tz=timezone.utc)
            db.session.commit()
            return

        # 5. Створюємо новий об'єкт транзакції
        new_tx = Transaction(
            account_id=account.id,
            transaction_id=tx_id,
            transaction_time=datetime.fromtimestamp(tx_data["time"], tz=timezone.utc),
            description=tx_data.get("description"),
            amount=tx_data["amount"],
            original_amount=tx_data.get("originalAmount"),
            currency_code=tx_data["currencyCode"],
            balance=tx_data["balance"],
            mcc=tx_data.get("mcc"),
            merchant_name=tx_data.get("merchantName"),
            cashback_amount=tx_data.get("cashbackAmount"),
            commission_rate=tx_data.get("commissionRate"),
            hold=tx_data.get("hold", False),
            comment=tx_data.get("comment"),
            receipt_id=tx_data.get("receiptId"),
            invoice_id=tx_data.get("invoiceId"),
            counter_edrpou=tx_data.get("counterEdrpou"),
            counter_iban=tx_data.get("counterIban"),
            counter_name=tx_data.get("counterName")
        )
        db.session.add(new_tx)

        # 6. Оновлюємо баланс акаунту та час останньої синхронізації
        account.balance = tx_data["balance"]
        account.last_sync_time = datetime.now(tz=timezone.utc)

        # 7. Зберігаємо зміни
        db.session.commit()
        logger.info(f"[process_webhook_transaction] Processed tx {tx_id} for account {monobank_account_id}")

    except IntegrityError:
        db.session.rollback()
        logger.warning(f"[process_webhook_transaction] IntegrityError: tx {tx_id} duplicate inserted concurrently")

        try:
            acc = db.session.query(Account).filter_by(account_id=monobank_account_id).first()
            if acc and "balance" in tx_data:
                acc.balance = tx_data["balance"]
                acc.last_sync_time = datetime.now(tz=timezone.utc)
                db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"[process_webhook_transaction] Failed to update balance on retry for tx {tx_id}: {e}")

    except Exception as e:
        db.session.rollback()
        logger.error(f"[process_webhook_transaction] Error processing tx {tx_id} for account {monobank_account_id}: {str(e)}", exc_info=True)