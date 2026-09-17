# Monthly Report — Implementation Plan

## Overview

Automated monthly financial report: Celery Beat triggers on the 1st of each month,
queries user transactions, generates a 5-page PDF, stores it in MinIO, persists
aggregations in PostgreSQL, and emails the PDF to the user.

---

## Architecture

```
Celery Beat (1st of month, 08:00 UTC)
      │
      ▼
generate_monthly_reports          ← fan-out task (src/tasks/reports.py)
      │
      ├─→ generate_single_report(user_1, year, month)
      ├─→ generate_single_report(user_2, year, month)
      └─→ ...
              │
              ▼
   ┌────────────────────────────────────────────┐
   │  1. ReportDataService.build()              │  ← src/services/report/report_data.py
   │     Query DB → aggregated dict             │
   │                                            │
   │  2. ReportPdfService.generate()            │  ← src/services/report/report_pdf.py
   │     Dict → 5-page PDF (WeasyPrint)         │
   │                                            │
   │  3. StorageService.upload_pdf()            │  ← src/services/storage.py
   │     PDF bytes → MinIO → URL                │
   │                                            │
   │  4. EmailService.send_report()             │  ← src/services/email.py
   │     PDF attachment → user's inbox          │
   │                                            │
   │  5. MonthlyReport row updated              │  ← src/models/monthly_report.py
   │     status = "delivered", pdf_url, JSONB   │
   └────────────────────────────────────────────┘
```

---

## File Map

| File | Purpose | Status |
|------|---------|--------|
| `src/models/mcc.py` | `Mcc` model — MCC code → category mapping table | ✅ Done |
| `src/cli/seed_mcc.py` | `flask seed-mcc` — populate mcc_codes from dataset | ✅ Done |
| `data/mcc-loc.json` | Sominemo MCC dataset (981 codes, Ukrainian) | ✅ Done |
| `src/services/report/report_data.py` | `ReportDataService` — DB → aggregated dict (MCC via SQL join) | 🔲 Stub |
| `src/services/report/report_pdf.py` | `ReportPdfService` — dict → PDF bytes | 🔲 Stub |
| `src/services/report/report_theme.py` | Design system (charts, palette, CSS) | ✅ Moved from scripts/ into report package |
| `src/services/email.py` | `EmailService` — SMTP with PDF attachment | 🔲 Stub |
| `src/services/storage.py` | `StorageService` — MinIO upload | 🔲 Stub |
| `src/models/monthly_report.py` | `MonthlyReport` model — JSONB + pdf_url | 🔲 Stub (needs migration) |
| `src/tasks/reports.py` | Celery tasks — orchestration | 🔲 Stub |
| `src/celery_app.py` | Beat schedule entry added | ✅ Done |
| `docker-compose.yml` | MinIO service added | ✅ Done |
| `Dockerfile` | WeasyPrint system deps added | ✅ Done |
| `pyproject.toml` | weasyprint, matplotlib, minio in main deps | ✅ Done |
| `.env.example` | MINIO_* and MAIL_* variables documented | ✅ Done |
| `src/config.py` | Config class has MINIO_* and MAIL_* | ✅ Done |

---

## Implementation Milestones

### Milestone 1: Generate the PDF from Real Data

**Goal:** Given a user ID and month, produce a correct PDF with real transaction data.

| Step | File | What to implement |
|------|------|-------------------|
| 1.1 | `src/models/mcc.py` + `src/cli/seed_mcc.py` | MCC model (`mcc_codes` table) and `flask seed-mcc` — populate categories/descriptions from `data/mcc-loc.json`. **Model and CLI already exist**; this step is to run the seed and verify the table is populated (see README → "Seeding MCC Data"). |
| 1.2 | `src/services/report/report_data.py` | `ReportDataService.build()` — all private methods that query transactions, group by category, compute daily series, build comparison baselines. MCC → category/description is resolved with a SQL `LEFT OUTER JOIN` to `mcc_codes` (`Transaction.mcc == Mcc.code`), not an in-memory service. |
| 1.3 | `src/services/report/report_pdf.py` | `ReportPdfService.generate()` — call chart builders, render Jinja template, return PDF bytes. Copy `TEMPLATE` string from `scripts/generate_monthly_report.py` |
| 1.4 | Migration | Run `flask db migrate -m "add monthly_reports table"` + `flask db upgrade` |

**How to verify:** In Flask shell or a test:
```python
# Ensure MCC data is seeded first (step 1.1):
#   uv run flask --app src:create_app seed-mcc
from src.services.report.report_data import ReportDataService
from src.services.report.report_pdf import ReportPdfService

data = ReportDataService().build(user_id=1, year=2026, month=7)
pdf = ReportPdfService().generate(data)
with open("/tmp/test-report.pdf", "wb") as f:
    f.write(pdf)
# Open /tmp/test-report.pdf — should have 5 pages with real data.
```

---

### Milestone 2: Deliver via Email

**Goal:** The generated PDF arrives in the user's inbox.

| Step | File | What to implement |
|------|------|-------------------|
| 2.1 | `src/services/email.py` | `EmailService.send_report()` — build EmailMessage, connect SMTP, send |
| 2.2 | `.env` | Set real MAIL_* credentials (Gmail app password works) |

**How to verify:**
```python
from src.services.email import EmailService
EmailService().send_report(
    to_email="you@gmail.com",
    user_name="Тест",
    month_name="Липень 2026",
    pdf_bytes=pdf,
    filename="test.pdf",
)
# Check inbox.
```

---

### Milestone 3: Persist & Orchestrate

**Goal:** Full pipeline runs automatically, stores results, is idempotent.

| Step | File | What to implement |
|------|------|-------------------|
| 3.1 | `src/services/storage.py` | `StorageService.upload_pdf()` — MinIO put_object, return URL |
| 3.2 | `src/tasks/reports.py` | `generate_monthly_reports()` — fan-out per user |
| 3.3 | `src/tasks/reports.py` | `generate_single_report()` — full pipeline with status tracking |
| 3.4 | `src/tasks/reports.py` | Serialize the JSONB-safe aggregations subset before storing (inline in `generate_single_report`) |

**How to verify:**
```bash
# Start services
docker compose up -d

# Trigger manually
docker compose exec celery_worker python -c "
from src.tasks.reports import generate_single_report
generate_single_report.delay(user_id=1, year=2026, month=7)
"

# Check results
docker compose exec web flask --app src:create_app shell
>>> from src.models.monthly_report import MonthlyReport
>>> MonthlyReport.query.first().to_dict()
# Should show status="delivered", pdf_url="http://minio:9000/..."
```

---

## MCC → Category Mapping

Source: [Sominemo/MCC-Localize-Dataset](https://github.com/Sominemo/MCC-Localize-Dataset) (981 codes, Ukrainian).

Stored in PostgreSQL table `mcc_codes` (model: `src/models/mcc.py`).
Populated via CLI: `flask seed-mcc` (script: `src/cli/seed_mcc.py`).

Category assignment uses range-based rules in `CATEGORY_RANGES` (defined in `src/cli/seed_mcc.py`):

| Category | Example MCCs | Count |
|----------|-------------|-------|
| Продукти | 5411, 5499 | 6 |
| Ресторани та кафе | 5812–5814 | 3 |
| Транспорт | 4011–4789, 5541–5542, 7511–7523 | 17 |
| Комунальні послуги | 4900 | 1 |
| Одяг та взуття | 5611–5699 | 12 |
| Здоров'я | 5912, 8011–8099 | 13 |
| Розваги | 5815–5818, 7832–7841, 7911–7999 | 22 |
| Підписки | 4899 | 1 |
| Освіта | 8211–8299 | 6 |
| Краса та догляд | 7230, 7297–7298 | 3 |
| Товари для дому | 5200–5261, 5712–5722 | 11 |
| Інше | everything else | 886 |

During report generation, `ReportDataService` (`src/services/report/report_data.py`)
resolves each transaction's category and description with a SQL `LEFT OUTER JOIN`
to `mcc_codes` (`Transaction.mcc == Mcc.code`). Transactions with a NULL or
unknown MCC fall back to `"Інше"` / `"Невідомо"` via `coalesce`. There is no
separate in-memory `MccService` — the database performs the mapping as part of
the transaction query.

---

## Report Pages

The PDF has 5 pages (defined in `src/services/report/report_pdf.py` template):

1. **Огляд** — masthead, 4 KPI tiles, показники місяця (6 stats), структура витрат (donut + category table)
2. **Найдорожчі транзакції** — top 20 expenses table with totals row
3. **Порівняння з середнім за пів року** — full-page dumbbell chart (current vs avg6 baseline)
4. **Ритм витрат** — calendar heatmap + daily bar chart with moving average
5. **Темп витрат і накопичення** — cumulative curve (vs prev month), jars, savings sparkline

Charts are generated by `src/services/report/report_theme.py` (matplotlib → base64 PNG).

---

## Comparison Baseline

The "Порівняння" page compares this month's category spending against the **average of all prior months** stored in `monthly_reports.aggregations` (JSONB).

- If user has ≥1 prior MonthlyReport → compute avg per category → show dumbbell chart.
- If user has 0 prior reports → skip the comparison page (first report has no baseline).

This means the first report is 4 pages, and subsequent ones are 5 pages.

---

## Dependencies

Added to main `dependencies` in `pyproject.toml`:
- `weasyprint==63.1` — PDF rendering
- `matplotlib==3.10.3` — chart generation
- `minio>=7.2` — S3-compatible storage client

System packages in `Dockerfile`:
- `libpango-1.0-0`, `libpangocairo-1.0-0`, `libgdk-pixbuf2.0-0`, `libcairo2`, `libffi-dev`

---

## Environment Variables

Added to `.env.example` and `src/config.py`:

```
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_SECURE=false
MINIO_BUCKET=reports

MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_DEFAULT_SENDER=noreply@mono-varta.local
```

---

## Docker Compose

New service: `minio` (ports 9000 API + 9001 console).
New volume: `minio_data`.

from celery import shared_task
Workers depend on `minio` being healthy before starting report tasks (handled by retry logic in the task, not docker depends_on).
