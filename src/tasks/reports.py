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
import traceback
from datetime import date

from celery import shared_task

from src import create_app
from src import db
from src.models import MonthlyReport, User

from src.services.email import EmailService
from src.services.storage import StorageService
from src.services.report.report_data import ReportDataService
from src.services.report.report_pdf import ReportPdfService
logger = logging.getLogger(__name__)
UKRAINIAN_MONTHS = {
    1: "Січень", 2: "Лютий", 3: "Березень", 4: "Квітень",
    5: "Травень", 6: "Червень", 7: "Липень", 8: "Серпень",
    9: "Вересень", 10: "Жовтень", 11: "Листопад", 12: "Грудень"
}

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
    """Fan-out task: generate reports for ALL users. [M3]"""
    app = create_app()
    with app.app_context():
        # 1. Determine report month = previous month
        today = date.today()
        if today.month == 1:
            year = today.year - 1
            month = 12
        else:
            year = today.year
            month = today.month - 1

        # 2. Fetch all user IDs from the DB
        user_ids = [user_id for (user_id,) in db.session.query(User.id).all()]

        # 3. Dispatch generate_single_report for each user
        for user_id in user_ids:
            generate_single_report.delay(user_id, year, month)

        # 4. Log dispatched count
        logger.info("Dispatched %d report generation tasks for %d-%02d", len(user_ids), year, month)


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
    """Generate, store, and deliver one user's monthly report."""
    app = create_app()
    with app.app_context():
        report = None
        try:
            # 1. Check if MonthlyReport already exists
            report = MonthlyReport.query.filter_by(
                user_id=user_id, year=year, month=month
            ).first()

            if report and report.status == "delivered":
                logger.info("Report for user_id=%d (%d-%02d) already delivered. Skipping.", user_id, year, month)
                return

            # 2. Create or set status = "pending"
            if not report:
                report = MonthlyReport(user_id=user_id, year=year, month=month, status="pending")
                db.session.add(report)
            else:
                report.status = "pending"
            db.session.commit()

            # 3. Instantiate ReportDataService and build
            data_service = ReportDataService()
            data = data_service.build(user_id, year, month)

            # 4. If build returns None -> status = "skipped"
            if not data:
                report.status = "skipped"
                db.session.commit()
                return

            # 5. Store aggregations (serializable subset directly inline)
            report.aggregations = {
                "total_expenses": data.get("total_expenses", 0),
                "total_income": data.get("total_income", 0),
                "savings": data.get("savings", 0),
                "transaction_count": data.get("tx_count", 0),
                "categories": [
                    {
                        "name": cat.get("name"),
                        "amount": cat.get("amount"),
                        "count": cat.get("count"),
                    }
                    for cat in data.get("categories", [])
                ],
            }

            # 6. Render PDF
            pdf_service = ReportPdfService()
            pdf_bytes = pdf_service.generate(data)

            # 7. Upload to MinIO
            storage_service = StorageService()
            url = storage_service.upload_pdf(user_id, year, month, pdf_bytes)

            # 8. Update report.pdf_url and status = "generated"
            report.pdf_url = url
            report.status = "generated"
            db.session.commit()

            # 9. Fetch user details
            user = User.query.get(user_id)
            if not user or not user.email:
                raise ValueError(f"User {user_id} not found or has no email")

            user_name = f"{user.first_name} {user.last_name}".strip() or user.email

            # Form Ukrainian month label inline
            month_name = f"{UKRAINIAN_MONTHS.get(month, '')} {year}"

            # 10. Send email
            email_service = EmailService()
            email_service.send_report(
                to_email=user.email,
                user_name=user_name,
                month_name=month_name,
                pdf_bytes=pdf_bytes,
                filename=f"mono-varta-{year}-{month:02d}.pdf",
            )

            # 11. Set status = "delivered"
            report.status = "delivered"

            # 12. Commit
            db.session.commit()
            logger.info("Report delivered successfully for user_id=%d (%d-%02d)", user_id, year, month)

        except Exception as exc:
            db.session.rollback()
            logger.error(
                "Error processing report for user_id=%d (%d-%02d): %s\n%s",
                user_id, year, month, str(exc), traceback.format_exc()
            )

            # 13. Set status = "failed", commit, re-raise
            if report:
                try:
                    report.status = "failed"
                    db.session.add(report)
                    db.session.commit()
                except Exception as status_err:
                    logger.error("Failed to set status to failed: %s", status_err)

            raise self.retry(exc=exc)
