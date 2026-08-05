"""
Celery application factory.

What is Celery?
    Celery is a task queue — it lets you run functions (tasks) in the background,
    outside of the web request/response cycle. For example:
    - Fetching transactions from Monobank API (slow, rate-limited)
    - Sending emails
    - Generating PDF reports

    Instead of making the user wait, you say: "I'll do this in the background"
    and return a response immediately.

How it works:
    1. Your Flask app sends a message to Redis (the "broker"): "run task X with args Y"
    2. A Celery worker process picks up the message and executes the task
    3. The result (if any) is stored back in Redis (the "result backend")

    Flask app  →  Redis (broker)  →  Celery Worker (executes the task)
                                           ↓
                                     Redis (result backend)

Why a separate file?
    Celery needs its own application object (like Flask has `app`).
    We create it here and connect it to Flask's config so both share
    the same settings (database URL, Redis URL, etc.)
"""

from celery import Celery
from celery.schedules import crontab

def make_celery(app):
    """
    Create a Celery instance tied to the Flask app.

    Why tie them together?
        Tasks often need Flask's context — for example, to access the database
        via SQLAlchemy or read config values. By wrapping tasks in app.app_context(),
        they can use `db.session`, `current_app.config`, etc.

    Args:
        app: The Flask application instance (created by create_app()).

    Returns:
        A configured Celery instance ready to run tasks.
    """
    celery = Celery(app.import_name)  # Name of the Celery app (uses Flask app's module name)

    # Configure Celery with the new-style settings (Celery 5.x format).
    # Old format used CELERY_ prefix (e.g., CELERY_BROKER_URL).
    # New format uses lowercase without prefix (e.g., broker_url).
    # We keep CELERY_* in Flask config for clarity, but map them here.
    celery.conf.update(
        # ─── Core Settings ───
        broker_url=app.config["CELERY_BROKER_URL"],
        result_backend=app.config["CELERY_RESULT_BACKEND"],

        # ─── Serialization ───
        # JSON is safer than pickle (default) — pickle can execute arbitrary code.
        # Always use JSON for task messages and results.
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],

        # ─── Timezone ───
        # Use UTC inside Celery to avoid daylight saving issues.
        timezone="UTC",
        enable_utc=True,

        # ─── Task Behavior ───
        # Late ack: acknowledge task AFTER it finishes (not before).
        # If the worker crashes mid-task, the task will be retried.
        task_acks_late=True,

        # Don't store results for tasks that don't need them (saves Redis memory).
        # Override per-task with @shared_task(ignore_result=False) when you need results.
        task_ignore_result=True,

        task_default_retry_delay=60,  # Wait 60s before retry (matches Monobank rate limit)
        task_max_retries=3, # Max 3 retries per task
    )

    # ─── Task Modules ───
    # Tell Celery where to find task functions.
    # We list the modules that contain tasks explicitly.
    # When you create a new task file (e.g., src/tasks/reports.py), add it here.
    celery.conf.include = ["src.tasks.sync"]

    # TODO [CELERY]: Add Celery Beat schedule for periodic tasks.
    # Beat is like cron — it sends tasks at fixed intervals.
    # Define the schedule here when you implement sync_transactions:
    #
    # from celery.schedules import crontab
    #
    # celery.conf.beat_schedule = {
    #     # Run transaction sync every 6 hours
    #     "sync-transactions-every-6h": {
    #         "task": "sync.sync_transactions",
    #         "schedule": crontab(hour="*/6", minute=0),
    #         "args": [],  # will need to loop over accounts
    #     },
    #     # Run account/jar sync every 2 hours
    #     "sync-accounts-every-2h": {
    #         "task": "sync.sync_user_accounts",
    #         "schedule": crontab(hour="*/2", minute=30),
    #         "args": [],  # will need to loop over users
    #     },
    # }
    celery.conf.beat_schedule = {
        "sync-transactions-every-6h": {
            "task": "src.tasks.sync.sync_transactions",
            "schedule": crontab(hour="*/6", minute=0),
            "args": [],
        },
        # Синхронізація акаунтів та банок кожні 2 години
        "sync-accounts-every-2h": {
            "task": "src.tasks.sync.sync_user_accounts",
            "schedule": crontab(hour="*/2", minute=30),
            "args": [],
        },
        }
    # TODO [CELERY]: Add task retry defaults for handling Monobank rate limits.
    # When Monobank returns 429 (Too Many Requests), tasks should retry automatically:
    #
    # celery.conf.update(
    #     task_default_retry_delay=60,    # Wait 60s before retry (matches Monobank rate limit)
    #     task_max_retries=3,             # Max 3 retries per task
    # )
    #
    # Then in your task:
    # @shared_task(bind=True, autoretry_for=(requests.exceptions.HTTPError,),
    #              retry_backoff=60, max_retries=3)
    # def sync_transactions(self, account_id):
    #     ...

    # ─── Flask App Context for Tasks ───
    # Make every task run inside Flask's application context.
    # Without this, tasks would crash when trying to use `db.session` or `current_app`.
    class ContextTask(celery.Task):
        """Wraps task execution in Flask's app context."""

        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask

    return celery
