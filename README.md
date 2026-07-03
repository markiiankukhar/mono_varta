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

### Users

| Method | Endpoint           | Description         | Body                            |
|--------|--------------------|---------------------|---------------------------------|
| GET    | `/api/users`       | List all users      | —                               |
| GET    | `/api/users/<id>`  | Get user by ID      | —                               |
| POST   | `/api/users`       | Create a new user   | `{"username": "", "email": ""}` |
| PUT    | `/api/users/<id>`  | Update user fields  | `{"username": ""}` (partial)    |
| DELETE | `/api/users/<id>`  | Delete a user       | —                               |


## Database Migrations

Migrations are managed with Flask-Migrate (Alembic).

```bash
# Apply all pending migrations
uv run flask --app src:create_app db upgrade

# Create a new migration after model changes
uv run flask --app src:create_app db migrate -m "describe your change"

# Rollback last migration
uv run flask --app src:create_app db downgrade
```

## Project Structure

```
src/
├── __init__.py         # Application factory
├── config.py           # Configuration (env variables)
├── database.py         # SQLAlchemy instance
├── models/             # Database models
│   └── user.py
├── routes/             # API blueprints
│   └── users.py
└── services/           # Business logic
    └── user_service.py
migrations/             # Alembic migrations (auto-generated)
```
