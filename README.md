# Mono Varta

Monobank Transaction Analytics

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) + Docker Compose
- [uv](https://docs.astral.sh/uv/getting-started/installation/) — for local development without Docker

## Quick Start (Docker)

```bash
# Clone and enter the project
git clone <repo-url>
cd mono_varta

# Copy environment variables
cp .env.example .env

# Start all services (Flask, Celery, Redis, PostgreSQL)
docker compose up -d

# Apply database migrations
docker compose exec web flask --app src:create_app db upgrade
```

The API is available at http://localhost:5000

### Services

| Service | Port | Description |
|---------|------|-------------|
| web | 5000 | Flask API server |
| celery_worker | — | Background task processor |
| celery_beat | — | Periodic task scheduler |
| redis | 6379 | Message broker for Celery |
| db | 5433 | PostgreSQL database |

### Useful Commands

```bash
# View logs for all services
docker compose logs -f

# View only worker logs
docker compose logs -f celery_worker

# Stop all services
docker compose down

# Stop and remove database volume (fresh start)
docker compose down -v

# Rebuild after changing dependencies
uv export --frozen --no-dev --no-hashes -o requirements.txt
docker compose build

# Verify Celery is working
docker compose exec celery_worker python -c "
from src.tasks.sync import health_check
health_check.delay()
print('Task sent! Check worker logs.')
"
```

## Local Development (without Docker)

```bash
# Install dependencies
uv sync

# Apply database migrations (uses SQLite by default)
uv run flask --app src:create_app db upgrade

# Start Flask
uv run flask --app src:create_app run --debug

# Start Celery worker (requires local Redis on localhost:6379)
uv run celery -A src:celery worker --loglevel=info

# Start Celery beat (scheduler)
uv run celery -A src:celery beat --loglevel=info
```

## Database Migrations

```bash
# Inside Docker:
docker compose exec web flask --app src:create_app db migrate -m "describe your change"
docker compose exec web flask --app src:create_app db upgrade
docker compose exec web flask --app src:create_app db downgrade

# Local (with uv):
uv run flask --app src:create_app db migrate -m "describe your change"
uv run flask --app src:create_app db upgrade
uv run flask --app src:create_app db downgrade
```

## Seeding MCC Data

The monthly report groups transactions by category using the `mcc_codes` table
(MCC → Ukrainian description + report category). Populate it with the `seed-mcc`
command, which reads `data/mcc-loc.json` (the Sominemo MCC dataset, ~981 codes)
and upserts every code. The command is **idempotent** — safe to re-run — and
prints a category distribution when it finishes.

Run it after applying migrations (the `mcc_codes` table must exist):

```bash
# Inside Docker:
docker compose exec web flask --app src:create_app seed-mcc

# Local (with uv):
uv run flask --app src:create_app seed-mcc
```

Expected output ends with a confirmation and a distribution table:

```
📦 Loaded 981 MCC codes from dataset.
✅ Upserted 981 MCC codes into mcc_codes table.

📊 Category distribution:
   Інше                       886
   Розваги                     22
   ...
```

## Adding Dependencies

```bash
# Add a new package
uv add <package-name>

# Re-export for Docker
uv export --frozen --no-dev --no-hashes -o requirements.txt

# Rebuild Docker image
docker compose build
```

## Testing

```bash
# Install test dependencies
uv sync --extra test

# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run a specific test file
uv run pytest tests/routes/test_users.py

# Run a specific test class or method
uv run pytest tests/routes/test_users.py::TestGetUser
uv run pytest tests/routes/test_users.py::TestGetUser::test_get_user_returns_profile

# Run with coverage report
uv run pytest --cov=src --cov-report=term-missing

# Skip test stubs (run only implemented tests)
uv run pytest -m "not skip"

# Run only tests marked as slow
uv run pytest -m slow
```

### Test Structure

```
tests/
├── conftest.py              # Shared fixtures (app, db, client, session)
├── factories.py             # Factory Boy factories for test data generation
├── routes/
│   ├── test_users.py        # User endpoint tests (GET implemented, others stubbed)
│   └── test_accounts.py     # Account/jar/transaction endpoint stubs
└── services/
    └── test_monobank.py     # MonobankService unit test stubs
```

### Writing New Tests

1. Use factories to create test data (not raw SQL or manual object creation)
2. Each test gets a fresh in-memory database — no cleanup needed
3. Use `pytest.mark.skip(reason="...")` for test stubs that aren't implemented yet
4. Mark slow/integration tests with `@pytest.mark.slow` or `@pytest.mark.integration`

## API Endpoints

#### Users
- `POST /api/users` — Register user with Monobank token
- `GET /api/users/{id}` — Get user profile with accounts and jars
- `PATCH /api/users/{id}` — Update user info
- `DELETE /api/users/{id}` — Delete user and all related data

#### Accounts
- `GET /api/accounts/{account_id}` — Get account details

#### Jars
- `GET /api/jars/{jar_id}` — Get jar details

#### Transactions
- `GET /api/accounts/{account_id}/transactions` — List transactions (with date_from, date_to, mcc, limit, offset)
