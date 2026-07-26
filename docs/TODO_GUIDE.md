# TODO Implementation Guide

Ordered batches for step-by-step implementation.  
Each batch builds on the previous one — complete them in order.

---

## Batch 1 — Fix Bugs (breaking things)

Quick fixes that prevent incorrect behavior. Start here.

| # | Tag | File | What to do |
|---|-----|------|------------|
| 1 | `[BUG]` | `models/user.py:4` | Replace `datetime.utcnow` with `datetime.now(timezone.utc)` |
| 2 | `[BUG]` | `models/account.py:24` | Same fix — `lambda: datetime.now(timezone.utc)` |
| 3 | `[BUG]` | `models/jar.py:21` | Same fix |
| 4 | `[BUG]` | `models/transaction.py:34` | Same fix |

> After: run `uv run flask --app src:create_app db migrate -m "fix utcnow deprecation"` if column defaults changed.

---

## Batch 2 — Models & Database (foundation for everything else)

Relationships, cascades, indexes — needed before implementing services.

| # | Tag | File | What to do |
|---|-----|------|------------|
| 9 | `[IMPROVEMENT]` | `models/user.py:23` | Add `db.relationship()` to User (accounts, jars) |
| 10 | `[IMPROVEMENT]` | `models/account.py:29` | Add relationship to User + back_populates |
| 11 | `[IMPROVEMENT]` | `models/account.py:90` | Add `ondelete="CASCADE"` to ForeignKey |
| 12 | `[IMPROVEMENT]` | `models/jar.py:11` | Add `ondelete="CASCADE"` to ForeignKey |
| 13 | `[IMPROVEMENT]` | `models/jar.py:25` | Add relationship back to User |
| 14 | `[IMPROVEMENT]` | `models/transaction.py:11` | Add `ondelete="CASCADE"` to ForeignKey |
| 15 | `[IMPROVEMENT]` | `models/transaction.py:38` | Add relationship back to Account |
| 16 | `[PERFORMANCE]` | `models/transaction.py:41` | Add indexes (transaction_time, mcc, transaction_id) |
| 17 | `[STYLE]` | `models/user.py:34` | Add `__repr__` to all models |

> After: run `db migrate -m "add relationships cascades indexes"` + `db upgrade`.

---

## Batch 3 — Routes Cleanup (better code structure)

With relationships in place, routes become simpler.

| # | Tag | File | What to do |
|---|-----|------|------------|
| 18 | `[IMPROVEMENT]` | `routes/user.py:173` | Add `to_dict()` methods to models |
| 19 | `[IMPROVEMENT]` | `routes/user.py:167` | Use `joinedload()` in queries (now that relationships exist) |
| 20 | `[IMPROVEMENT]` | `routes/user.py:239` | Simplify delete to `db.session.delete(user)` (cascades do the rest) |
| 21 | `[IMPROVEMENT]` | `routes/user.py:38` | Validate email format + check uniqueness |
| 22 | `[IMPROVEMENT]` | `routes/user.py:56` | Fix name splitting for patronymics |

> After: test all CRUD endpoints manually or with pytest.

---

## Batch 4 — Celery Tasks (background processing)

Move the slow Monobank sync out of HTTP requests.

| # | Tag | File | What to do |
|---|-----|------|------------|
| 23 | `[CELERY]` | `tasks/sync.py:126` | Implement `sync_transactions` task (bulk insert, rate limit retry) |
| 24 | `[CELERY]` | `tasks/sync.py:75` | Implement `sync_user_accounts` task |
| 25 | `[CELERY]` | `routes/user.py:98` | Replace sync fetch loop with `.delay()` calls |
| 26 | `[CELERY]` | `routes/user.py:128` | Remove inline insert logic (now lives in task) |
| 27 | `[CELERY]` | `celery_app.py:107` | Add task retry defaults (countdown=60 for rate limits) |
| 28 | `[CELERY]` | `services/monobank.py:90` | Remove `time.sleep` — Celery handles waiting via retry |
| 29 | `[CELERY]` | `celery_app.py:86` | Add Beat schedule (sync every 6h) |
| 30 | `[CELERY]` | `config.py:88` | Use separate Redis DB for results (optional) |

> After: `docker compose up`, test with `health_check.delay()`, then real tasks.

---

## Batch 5 — App Infrastructure (production readiness)

Polish and production config.

| # | Tag | File | What to do |
|---|-----|------|------------|
| 31 | `[IMPROVEMENT]` | `config.py:13` | Split into Dev/Prod/Test config classes |
| 32 | `[IMPROVEMENT]` | `database.py:3` | Add pool_pre_ping, pool_recycle, pool_size |
| 33 | `[IMPROVEMENT]` | `__init__.py:56` | Register global error handlers (404, 500 → JSON) |
| 34 | `[IMPROVEMENT]` | `__init__.py:74` | Configure structured logging |
| 35 | `[IMPROVEMENT]` | `__init__.py:87` | Add /health endpoint |
| 36 | `[IMPROVEMENT]` | `routes/__init__.py:6` | Auto-register blueprints from folder |
| 37 | `[IMPROVEMENT]` | `routes/user.py:16` | Extract business logic to services layer |
