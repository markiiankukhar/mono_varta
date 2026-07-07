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

### TODO Endpoints

#### Authentication & User Management
- [ ] `POST /api/users` — Register user with Monobank token
  - Accept: `monobank_token`, `first_name`, `last_name`, `email`
  - Validate token via Monobank `/personal/client-info`
  - Create user + fetch and store initial accounts + jars, on background fetch transactions 
  - Return: user profile with accounts list
  
- [ ] `GET /api/users/{id}` — Get user profile
  - Return: user info + list of accounts + jars
  
- [ ] `PUT /api/users/{id}` — Update user info
  - Allow: first_name, last_name, email
  - Return: updated user profile
  
- [ ] `DELETE /api/users/{id}` — Delete user account
  - Delete user + cascade delete accounts, transactions, jars

#### Accounts Management
- [ ] `GET /api/users/{user_id}/accounts` — List user's Monobank accounts
  - Return: accounts with current balance, type, currency, IBAN
  
- [ ] `POST /api/users/{user_id}/sync` — Sync accounts from Monobank
  - Fetch latest account info (balance, credit limit, type)
  - Update local account records
  - Return: sync status and updated accounts
  
- [ ] `GET /api/accounts/{account_id}` — Get account details
  - Return: balance, type, currency, transactions count, last sync time

#### Transactions
- [ ] `GET /api/accounts/{account_id}/transactions` — List transactions
  - Query params: `date_from`, `date_to`, `category`, `min_amount`, `max_amount`, `limit`, `offset`
  - Return: paginated transaction list with merchant info, MCC, cashback
  - Data source: Monobank `/personal/statement/{account}/{from}/{to}`
  
- [ ] `POST /api/accounts/{account_id}/sync-transactions` — Sync transactions for date range
  - Query params: `date_from`, `date_to` (defaults to last 31 days)
  - Handle Monobank's 31-day + 1hr max range (split into batches if needed)
  - Fetch + insert/update transactions (upsert by Monobank transaction id)
  - Return: count of new/updated transactions
  
- [ ] `GET /api/accounts/{account_id}/stats` — Transaction statistics
  - Return: monthly spending by category, top merchants, avg transaction size
  - Query params: `date_from`, `date_to`, `group_by` (day/week/month)

#### Jars (Savings Goals — Read-only from Monobank)
- [ ] `GET /api/users/{user_id}/jars` — List all jars
  - Return: list of jars with balance, goal, progress
  - Data from Monobank `/personal/client-info` (fetched during sync)
  
- [ ] `GET /api/users/{user_id}/jars/{jar_id}` — Get jar details
  - Return: jar info with balance, goal, progress percent
  
- [ ] `POST /api/users/{user_id}/sync-jars` — Sync jars from Monobank
  - Fetch latest jar info (balance, goals)
  - Upsert jar records in DB
  - Return: sync status and updated jars

#### Analytics & Insights
- [ ] `GET /api/accounts/{account_id}/categories` — Get MCC categories
  - Return: list of transaction categories with spending totals
  - Query params: `date_from`, `date_to`
  
- [ ] `GET /api/users/{user_id}/spending-trends` — Spending trends
  - Return: month-over-month comparison, category breakdown
  - Query params: `months` (default 6)
  
- [ ] `GET /api/users/{user_id}/budget-analysis` — Budget vs actual (jar-based)
  - Return: progress towards each jar goal, spending velocity
  
- [ ] `GET /api/accounts/{account_id}/merchants` — Top merchants
  - Return: merchants by total spending, frequency
  - Query params: `limit`, `date_from`, `date_to`

---

## Background Jobs

### TODO Background Jobs

#### Transaction Sync Jobs
- [ ] **Periodic Transaction Sync** — Run every 6-12 hours per account
  - For each user's account: fetch transactions from last sync to now
  - Handle 31-day limit by batching if span > 31 days
  - Upsert transactions (skip duplicates by Monobank transaction ID)
  - Update last_sync_time on account
  - Handle rate limits gracefully (queue, delay, retry)

- [ ] **Transction PDF Report on email** 

#### Account & Jar Sync Jobs
- [ ] **Periodic Account Sync** — Run every 2 hours per user
  - Call Monobank `/personal/client-info`
  - Update account balances, credit limits, types
  - Sync jar balances and goals
  - Detect new accounts/jars and insert them
  - Respect 1 req/60s rate limit

#### Webhook Listener (Real-time Updates)
- [ ] **Transaction Webhook Handler** — Receive live Monobank events
  - Endpoint: `POST /api/webhooks/transactions`
  - Receive: `{type: "StatementItem", data: {account, statementItem}}`
  - Validate signature (if Monobank signs webhooks)
  - Upsert transaction immediately
  - Return HTTP 200 for success
  - Log failures and retry logic for failed insertions

#### Analytics & Cleanup Jobs
- [ ] **Transction PDF Report on email** 

---

## Database Structure

### Schema Overview

```
User (1) ──┬─── (Many) Account
           ├─── (Many) Jar
           └─── (Many) SyncJob

Account (1) ────── (Many) Transaction

Transaction (Many) ─── (One) Account
```

### Tables & Relationships

#### `user`
Stores authenticated users with their Monobank API tokens.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID/Integer | PK | Primary key |
| `first_name` | String(100) | NOT NULL | User's first name |
| `last_name` | String(100) | NOT NULL | User's last name |
| `email` | String(255) | NOT NULL, UNIQUE | User's email |
| `monobank_token` | String(255) | NOT NULL, UNIQUE | Encrypted Monobank API token |
| `client_id` | String(50) | UNIQUE | Monobank client ID from `/personal/client-info` |
| `created_at` | DateTime | NOT NULL | Account creation timestamp |
| `updated_at` | DateTime | NOT NULL | Last update timestamp |

#### `account`
Stores user's Monobank accounts/cards.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID/Integer | PK | Primary key |
| `user_id` | UUID/Integer | FK → user | Foreign key to user |
| `account_id` | String(50) | NOT NULL, UNIQUE (per user) | Monobank account ID |
| `type` | String(20) | NOT NULL | Account type (black, white, fop, etc.) |
| `currency_code` | Integer | NOT NULL | ISO 4217 currency code (e.g., 980 for UAH) |
| `iban` | String(34) | | International Bank Account Number |
| `balance` | BigInteger | NOT NULL | Current balance in smallest currency unit |
| `credit_limit` | BigInteger | | Credit limit if applicable |
| `cashback_type` | String(20) | | Cashback type (UAH, Miles, etc.) |
| `masked_pan` | JSON | | Masked card numbers (array) |
| `last_sync_time` | DateTime | | Last transaction sync timestamp |
| `created_at` | DateTime | NOT NULL | Account creation timestamp |
| `updated_at` | DateTime | NOT NULL | Last update timestamp |

#### `transaction`
Stores transactions fetched from Monobank statement API.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID/Integer | PK | Primary key |
| `account_id` | UUID/Integer | FK → account | Foreign key to account |
| `transaction_id` | String(100) | NOT NULL, UNIQUE | Monobank transaction ID (for deduplication) |
| `amount` | BigInteger | NOT NULL | Transaction amount (negative = debit, positive = credit) |
| `original_amount` | BigInteger | | Original amount if multi-currency |
| `currency_code` | Integer | NOT NULL | ISO 4217 currency code |
| `balance` | BigInteger | NOT NULL | Account balance after transaction |
| `description` | String(500) | | Transaction description |
| `mcc` | Integer | | Merchant Category Code |
| `merchant_name` | String(255) | | Merchant name |
| `cashback_amount` | BigInteger | | Cashback earned |
| `commission_rate` | Decimal(5,2) | | Commission percentage |
| `hold` | Boolean | NOT NULL | Whether transaction is on hold |
| `comment` | String(500) | | User comment |
| `receipt_id` | String(50) | | Receipt identifier |
| `invoice_id` | String(50) | | Invoice identifier |
| `counter_edrpou` | String(50) | | Merchant registration code |
| `counter_iban` | String(34) | | Merchant IBAN |
| `counter_name` | String(255) | | Merchant legal name |
| `transaction_time` | DateTime | NOT NULL | Transaction timestamp |
| `created_at` | DateTime | NOT NULL | Record creation timestamp |
| `updated_at` | DateTime | NOT NULL | Last update timestamp |

#### `jar`
Stores user's savings jars/goals fetched from Monobank.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID/Integer | PK | Primary key |
| `user_id` | UUID/Integer | FK → user | Foreign key to user |
| `jar_id` | String(50) | NOT NULL, UNIQUE (per user) | Monobank jar ID |
| `title` | String(255) | NOT NULL | Jar title/name |
| `description` | String(500) | | Jar description |
| `currency_code` | Integer | NOT NULL | ISO 4217 currency code |
| `balance` | BigInteger | NOT NULL | Current jar balance |
| `goal` | BigInteger | | Goal amount for the jar |
| `created_at` | DateTime | NOT NULL | Jar creation timestamp |
| `updated_at` | DateTime | NOT NULL | Last update timestamp (synced from Monobank) |

#### `sync_job` (Optional, for tracking background jobs)
Stores metadata about background sync operations for monitoring and debugging.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID/Integer | PK | Primary key |
| `user_id` | UUID/Integer | FK → user | Foreign key to user |
| `account_id` | UUID/Integer | FK → account | Foreign key to account (nullable for user-level syncs) |
| `job_type` | String(50) | NOT NULL | Job type (transaction_sync, account_sync, jar_sync) |
| `status` | String(20) | NOT NULL | Status (pending, running, completed, failed) |
| `date_from` | DateTime | | Date range start for transaction syncs |
| `date_to` | DateTime | | Date range end for transaction syncs |
| `records_processed` | Integer | | Count of records processed |
| `records_created` | Integer | | Count of new records created |
| `records_updated` | Integer | | Count of existing records updated |
| `error_message` | Text | | Error details if job failed |
| `started_at` | DateTime | | Job start timestamp |
| `completed_at` | DateTime | | Job completion timestamp |
| `created_at` | DateTime | NOT NULL | Record creation timestamp |

### Indexes

- `user(email)` — for fast user lookup by email
- `user(monobank_token)` — for token validation
- `account(user_id)` — for user's accounts query
- `account(account_id, user_id)` — unique constraint per user
- `transaction(account_id)` — for account's transactions query
- `transaction(transaction_id)` — for deduplication on upsert
- `transaction(transaction_time)` — for date range queries
- `transaction(mcc)` — for category/spending analysis
- `jar(user_id)` — for user's jars query
- `sync_job(user_id, created_at)` — for job history queries

---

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
