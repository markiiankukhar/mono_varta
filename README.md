# Mono Varta

Monobank Transaction Analytics

## Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/getting-started/installation/) — fast Python package manager

## Setup

```bash
# Clone the repository
git clone <repo-url>
cd mono_varta

# Install dependencies (creates .venv automatically, uses uv.lock)
uv sync

# Apply database migrations
uv run flask --app src:create_app db upgrade
```

## Running

```bash
uv run flask --app src:create_app run --debug
```

The server starts at http://127.0.0.1:5000

## API Endpoints


## Database Migrations

Migrations are managed with Flask-Migrate, a Flask wrapper around Alembic.

```bash
# Initialize the migrations folder
uv run flask --app src:create_app db init

# Autogenerate a migration from model changes
uv run flask --app src:create_app db migrate -m "describe your change"

# Apply all pending migrations
uv run flask --app src:create_app db upgrade

# Rollback the last migration
uv run flask --app src:create_app db downgrade

# Rollback to a specific revision
uv run flask --app src:create_app db downgrade <revision>

# Show current revision applied to the database
uv run flask --app src:create_app db current

# Show migration history
uv run flask --app src:create_app db history

# Create an empty migration to write manually
uv run flask --app src:create_app db revision -m "describe your change"
```

Notes:
- New models must be imported in `src/models/__init__.py` so Alembic's autogenerate can detect them.
- Always review generated files under `migrations/versions/` before applying — autogenerate doesn't always catch column types, nullability, indexes, foreign keys, or `ondelete` behavior correctly.
- Migration files are ordered via a revision chain (`down_revision` points to the previous revision), so apply them in order with `db upgrade`.

## Project Structure

```
src/
├── __init__.py         # Application factory
├── config.py           # Configuration (env variables)
├── database.py         # SQLAlchemy instance
├── models/             # Database models
├── routes/             # API blueprints
└── services/           # Business logic
migrations/             # Alembic migrations (auto-generated)
```
