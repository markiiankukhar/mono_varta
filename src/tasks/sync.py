"""
Monobank synchronization tasks.

TODO [CELERY]: Implement background tasks for syncing data from Monobank API.

These tasks will run in the background (via Celery workers) so the user
doesn't wait for slow API calls during HTTP requests.

─── How it works ───

1. User hits POST /api/users (registers with monobank_token)
2. Flask route saves the user to DB and returns response immediately
3. Flask route calls: sync_transactions.delay(account_id=123)
4. .delay() puts a message in Redis and returns instantly (non-blocking!)
5. Celery worker picks up the message and runs sync_transactions()
6. Worker fetches data from Monobank API and saves to DB

─── Example: triggering a task from a route ───

    # In src/routes/user.py:
    from src.tasks.sync import sync_transactions

    @users_bp.route("", methods=["POST"])
    def create_user():
        # ... validate, save user to DB ...

        # Trigger background sync for each account (returns immediately)
        db_accounts = Account.query.filter_by(user_id=user.id).all()
        for db_account in db_accounts:
            sync_transactions.delay(account_id=db_account.id)

        return success_response(
            data={"user_id": user.id},
            message="User created. Transactions are syncing in the background.",
            status_code=201,
        )

─── Example: checking task status (optional) ───

    result = sync_transactions.delay(account_id=123)
    result.id        # "4b67d80f-f524-4d52-..."  (unique task ID)
    result.status    # "PENDING" → "STARTED" → "SUCCESS" or "FAILURE"
    result.get(timeout=30)  # blocks until task completes (use sparingly!)

─── Running the worker locally (without Docker) ───

    uv run celery -A src:celery worker --loglevel=info
"""

from celery import shared_task


# ─── Why @shared_task instead of @celery.task? ────────────────────────────────
# @shared_task doesn't need to import the celery instance directly.
# This avoids circular imports: tasks → src/__init__.py → tasks (boom!)
# It automatically binds to whichever Celery app is active.


@shared_task(name="sync.health_check")
def health_check():
    """
    Simple task to verify Celery is working.

    How to test:
        docker compose exec celery_worker python -c "
            from src.tasks.sync import health_check
            result = health_check.delay()
            print(result.get(timeout=10))  # Should print 'ok'
        "
    """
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
