"""Monthly report persistence model.

Stores:
- PDF URL (MinIO link) for download/resend.
- Computed aggregations as JSONB for historical comparison (avg over months).
- Status for tracking the generation pipeline.
"""

from datetime import UTC, datetime

from src.database import db


class MonthlyReport(db.Model):
    """One row per user per month. Stores report metadata + aggregated data.

    Statuses:
        pending   — Row created, generation not started yet.
        generated — PDF created and uploaded to MinIO.
        delivered — Email sent successfully.
        failed    — An error occurred during generation or delivery.
        skipped   — User had no transactions in this month.
    """

    __tablename__ = "monthly_reports"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    month = db.Column(db.Integer, nullable=False)

    # URL to the PDF in MinIO (e.g. "http://minio:9000/reports/1/2026-07.pdf").
    pdf_url = db.Column(db.String(512), nullable=True)

    # Full computed aggregations stored as JSONB.
    # Shape matches the dict returned by ReportDataService.build().
    # Used for historical comparison: avg over prior months.
    aggregations = db.Column(db.JSON, nullable=True)

    # Pipeline status tracking.
    status = db.Column(db.String(20), nullable=False, default="pending")

    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    user = db.relationship("User", backref="monthly_reports")

    __table_args__ = (
        db.UniqueConstraint("user_id", "year", "month", name="uq_user_year_month"),
    )

    def to_dict(self) -> dict:
        """Serialize for API responses (without full aggregations — too large)."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "year": self.year,
            "month": self.month,
            "pdf_url": self.pdf_url,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<MonthlyReport user={self.user_id} {self.year}-{self.month:02d} [{self.status}]>"
