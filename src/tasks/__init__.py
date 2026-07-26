"""
Background tasks package.

This package contains all Celery tasks — functions that run in the background.
Each file groups related tasks (e.g., sync.py for Monobank sync tasks).

How to add a new task:
    1. Create a new file in this folder (e.g., src/tasks/reports.py)
    2. Use the @shared_task decorator (avoids circular imports)
    3. Add the module to celery.conf.include in src/celery_app.py
"""
