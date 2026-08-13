"""Monobank synchronization tasks."""

import logging
from datetime import UTC, datetime

from celery import shared_task
from flask import current_app
from sqlalchemy.exc import IntegrityError

from src.database import db
from src.models.account import Account
from src.models.jar import Jar
from src.models.transaction import Transaction
from src.models.user import User

logger = logging.getLogger(__name__)


@shared_task(name="sync.health_check")
def health_check():
    """Simple task to verify Celery is working."""
    logger.info("Celery is alive and processing tasks!")
    return "ok"


# ─── Dispatcher tasks (called by Beat schedule) ─────────────────────────────


@shared_task(name="sync.sync_all_user_accounts")
def sync_all_user_accounts():
    """Dispatch sync_user_accounts for every registered user."""
    user_ids = [uid for (uid,) in db.session.query(User.id).all()]
    for user_id in user_ids:
        sync_user_accounts.delay(user_id)
    logger.info("Dispatched sync_user_accounts for %d users", len(user_ids))


@shared_task(name="sync.sync_all_transactions")
def sync_all_transactions():
    """Dispatch sync_transactions for every account."""
    account_ids = [aid for (aid,) in db.session.query(Account.id).all()]
    for account_id in account_ids:
        sync_transactions.delay(account_id)
    logger.info("Dispatched sync_transactions for %d accounts", len(account_ids))


# ─── Per-entity tasks ────────────────────────────────────────────────────────


@shared_task(bind=True, name="sync.sync_user_accounts", max_retries=3)
def sync_user_accounts(self, user_id):
    """
    Fetch and update accounts + jars for a user from Monobank API.

    Triggered from: POST /api/users (after user registration) or Beat schedule.
    """
    user = db.session.get(User, user_id)
    if not user:
        logger.warning("User %s not found, skipping sync_user_accounts.", user_id)
        return

    monobank = current_app.monobank
    try:
        data = monobank.get_client_info(user.monobank_token)
    except Exception as e:
        status = getattr(e, "status_code", None)
        if status == 429:
            logger.warning("Rate limit hit for user %s. Retrying in 60s.", user_id)
            raise self.retry(exc=e, countdown=60) from e
        raise

    # Update user name fields from Monobank response
    mono_name = data.get("name", "")
    if mono_name:
        parts = mono_name.split(maxsplit=2)
        if len(parts) >= 1:
            user.last_name = parts[0]
        if len(parts) >= 2:
            user.first_name = parts[1]

    saved_accounts = []

    # Upsert accounts
    for acc_data in data.get("accounts", []):
        account_id_str = acc_data["id"]

        account = (
            db.session.query(Account)
            .filter_by(
                user_id=user.id,
                account_id=account_id_str,
            )
            .first()
        )

        if not account:
            account = Account(user_id=user.id, account_id=account_id_str)
            db.session.add(account)

        account.type = acc_data.get("type")
        account.balance = acc_data.get("balance", 0)
        account.currency_code = acc_data.get("currencyCode")
        account.iban = acc_data.get("iban")
        account.masked_pan = acc_data.get("maskedPan", [])

        saved_accounts.append(account)

    # Upsert jars
    for jar_data in data.get("jars", []):
        jar_id_str = jar_data["id"]

        jar = (
            db.session.query(Jar)
            .filter_by(
                user_id=user.id,
                jar_id=jar_id_str,
            )
            .first()
        )

        if not jar:
            jar = Jar(user_id=user.id, jar_id=jar_id_str)
            db.session.add(jar)

        jar.title = jar_data.get("title")
        jar.balance = jar_data.get("balance", 0)
        jar.goal = jar_data.get("goal")
        jar.currency_code = jar_data.get("currencyCode")

    db.session.commit()

    for account in saved_accounts:
        sync_transactions.delay(account.id)

    logger.info("Successfully synced accounts & jars for user %s.", user_id)


@shared_task(bind=True, name="sync.sync_transactions", max_retries=3)
def sync_transactions(self, account_id):
    """
    Fetch recent transactions for an account from Monobank.

    Triggered from:
        - POST /api/users route (after accounts are saved)
        - Celery Beat schedule (periodic, every 6 hours)
    """
    account = db.session.get(Account, account_id)
    if not account:
        logger.warning("Account %s not found, skipping sync_transactions.", account_id)
        return

    now = datetime.now(tz=UTC)
    start_of_year = datetime(now.year, 1, 1, tzinfo=UTC)
    start_time = account.last_sync_time or start_of_year

    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=UTC)

    # Skip if already recently synced (less than 5 minutes since last sync)
    if (now - start_time).total_seconds() < 300:
        logger.info("Account %s is up-to-date.", account_id)
        return

    monobank = current_app.monobank
    token = account.user.monobank_token

    try:
        transactions = monobank.get_statements(
            token=token,
            account_id=account.account_id,
            date_from=start_time,
            date_to=now,
        )
    except Exception as e:
        status = getattr(e, "status_code", None)
        if status == 429:
            logger.warning("Rate limit hit for account %s. Retrying in 60s.", account_id)
            raise self.retry(exc=e, countdown=60) from e
        raise

    if transactions:
        # Deduplication: fetch existing transaction IDs for this account
        existing_tx_ids = set(
            tx_id
            for (tx_id,) in db.session.query(Transaction.transaction_id)
            .filter(Transaction.account_id == account.id)
            .all()
        )

        mappings = [
            {
                "account_id": account.id,
                "transaction_id": tx["id"],
                "transaction_time": datetime.fromtimestamp(tx["time"], tz=UTC),
                "description": tx.get("description"),
                "amount": tx["amount"],
                "currency_code": tx["currencyCode"],
                "balance": tx["balance"],
                "mcc": tx.get("mcc"),
                "hold": tx.get("hold", False),
            }
            for tx in transactions
            if tx["id"] not in existing_tx_ids
        ]

        if mappings:
            db.session.bulk_insert_mappings(Transaction, mappings)

    account.last_sync_time = now
    db.session.commit()
    logger.info(
        "Successfully synced %d new transactions for account %s.", len(mappings) if transactions else 0, account_id
    )


# ─── Webhook transaction processing ──────────────────────────────────────────


@shared_task(name="sync.process_webhook_transaction")
def process_webhook_transaction(monobank_account_id: str, tx_data: dict):
    """
    Process a single transaction received via Monobank webhook.

    Idempotent: handles duplicates gracefully via unique constraint.
    """
    tx_id = tx_data.get("id")

    try:
        account = db.session.query(Account).filter_by(account_id=monobank_account_id).first()

        if not account:
            logger.error("Account %s not found for tx %s", monobank_account_id, tx_id)
            return

        # Check if transaction already exists (idempotency)
        existing_tx = (
            db.session.query(Transaction)
            .filter_by(
                account_id=account.id,
                transaction_id=tx_id,
            )
            .first()
        )

        if existing_tx:
            logger.info("Tx %s already exists. Updating balance only.", tx_id)
            account.balance = tx_data.get("balance", account.balance)
            account.last_sync_time = datetime.now(tz=UTC)
            db.session.commit()
            return

        new_tx = Transaction(
            account_id=account.id,
            transaction_id=tx_id,
            transaction_time=datetime.fromtimestamp(tx_data["time"], tz=UTC),
            description=tx_data.get("description"),
            amount=tx_data["amount"],
            currency_code=tx_data["currencyCode"],
            balance=tx_data["balance"],
            mcc=tx_data.get("mcc"),
            hold=tx_data.get("hold", False),
        )
        db.session.add(new_tx)

        account.balance = tx_data["balance"]
        account.last_sync_time = datetime.now(tz=UTC)

        db.session.commit()
        logger.info("Processed tx %s for account %s", tx_id, monobank_account_id)

    except IntegrityError:
        db.session.rollback()
        logger.warning("IntegrityError: tx %s duplicate inserted concurrently", tx_id)

        # Still try to update the balance
        try:
            acc = db.session.query(Account).filter_by(account_id=monobank_account_id).first()
            if acc and "balance" in tx_data:
                acc.balance = tx_data["balance"]
                acc.last_sync_time = datetime.now(tz=UTC)
                db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error("Failed to update balance on retry for tx %s: %s", tx_id, e)

    except Exception as e:
        db.session.rollback()
        logger.error("Error processing tx %s for account %s: %s", tx_id, monobank_account_id, e, exc_info=True)
