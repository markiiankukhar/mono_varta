"""Monthly report generation Celery tasks.

Orchestrates: data aggregation → PDF → MinIO upload → email → status update.

Triggered by Celery Beat on the 1st of each month at 08:00 UTC.
Can also be triggered manually:
    from src.tasks.reports import generate_single_report
    generate_single_report.delay(user_id=1, year=2026, month=7)

────────────────────────────────────────────────────────────────────────────
Milestone map (see docs/monthly-report-implementation-plan.md)
────────────────────────────────────────────────────────────────────────────
This file is the orchestration layer. Its pieces are implemented across
milestones, so each function (and each step inside generate_single_report) is
tagged with the milestone that first requires it:

    [M1]  Generate the PDF from real data
          → ReportDataService.build() + ReportPdfService.generate()
    [M2]  Deliver via email
          → EmailService.send_report() step
    [M3]  Persist & orchestrate (full automated, idempotent pipeline)
          → generate_monthly_reports() fan-out
          → generate_single_report() status tracking + StorageService upload
          → serialize the aggregations subset before storing to JSONB

Until M3, generate_single_report is exercised only in pieces (call
ReportDataService/ReportPdfService directly per the M1 verify snippet); the
whole task orchestration is wired up in M3.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="reports.generate_monthly_reports")
def generate_monthly_reports():
    """Fan-out task: generate reports for ALL users.  [M3]

    Triggered by Celery Beat on the 1st of each month.

    Steps:
    1. [M3] Determine report month = previous month.
       e.g. if today = 2026-08-01, report month = (2026, 7).
    2. [M3] Fetch all user IDs from the DB.
    3. [M3] For each user, dispatch generate_single_report.delay(user_id, year, month).
    4. [M3] Log how many tasks were dispatched.
    """
    # TODO: implement (Milestone 3)
    pass


@shared_task(bind=True, name="reports.generate_single_report", max_retries=2)
def generate_single_report(self, user_id: int, year: int, month: int):
    """Generate, store, and deliver one user's monthly report.

    This is the main pipeline for a single user:
        DB query → PDF render → MinIO upload → email → done.

    The steps span all three milestones — the per-step [Mx] tags show what has
    to exist for that step to run. Before M3 the steps are not wired together
    here; they are validated individually (M1 builds/render, M2 email).

    Args:
        user_id: PK of the User.
        year: Report year.
        month: Report month (1–12).

    Steps:
    1.  [M3] Check if MonthlyReport already exists for this user/year/month.
        - If status == "delivered" → skip (idempotent, already done).
        - If status == "pending" or "failed" → proceed (retry).
    2.  [M3] Create or get the MonthlyReport row, set status = "pending".
    3.  [M1] Instantiate ReportDataService and call .build(user_id, year, month).
    4.  [M1] If build returns None (no transactions) → set status = "skipped",
        commit, return.  (status handling itself lands in M3.)
    5.  [M3] Store aggregations: report.aggregations = serializable subset of
        the data dict (only categories name/amount/count plus the scalar
        totals — exclude non-serializable fields like Transaction objects).
    6.  [M1] Instantiate ReportPdfService and call .generate(data) → pdf_bytes.
    7.  [M3] Instantiate StorageService and call
        .upload_pdf(user_id, year, month, pdf_bytes) → url.
    8.  [M3] Update report.pdf_url = url, report.status = "generated".
    9.  [M2] Fetch user email and name.
    10. [M2] Instantiate EmailService and call .send_report(
                to_email=user.email,
                user_name=f"{user.first_name} {user.last_name}",
                month_name=...,  # Ukrainian month label, e.g. "Липень 2026"
                pdf_bytes=pdf_bytes,
                filename=f"mono-varta-{year}-{month:02d}.pdf",
            )
    11. [M3] Update report.status = "delivered".
    12. [M3] Commit all changes.
    13. [M3] On any exception:
        - Set report.status = "failed".
        - Commit.
        - Log the error with full context (user_id, year, month, traceback).
        - Re-raise for Celery retry (max_retries=2).
    """
    # TODO: implement
    #   [M1] steps 3, 4, 6 — ReportDataService.build + ReportPdfService.generate
    #   [M2] steps 9, 10   — EmailService.send_report
    #   [M3] steps 1, 2, 5, 7, 8, 11, 12, 13 — status tracking, storage, retry
    pass
