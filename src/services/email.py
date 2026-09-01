"""Email delivery service.

Sends the monthly report PDF as an attachment via SMTP.
"""

import logging
import smtplib
from email.message import EmailMessage

from flask import current_app

logger = logging.getLogger(__name__)


class EmailService:
    """SMTP email sender for report delivery.

    Configuration (read from Flask app.config):
        MAIL_SERVER        — SMTP host (default: smtp.gmail.com)
        MAIL_PORT          — SMTP port (default: 587)
        MAIL_USE_TLS       — Whether to use STARTTLS (default: True)
        MAIL_USERNAME      — SMTP login
        MAIL_PASSWORD      — SMTP password / app password
        MAIL_DEFAULT_SENDER — From address

    Usage:
        service = EmailService()
        service.send_report(
            to_email="user@example.com",
            user_name="Олександр",
            month_name="Липень 2026",
            pdf_bytes=b"...",
            filename="mono-varta-2026-07.pdf",
        )
    """

    def send_report(
        self,
        to_email: str,
        user_name: str,
        month_name: str,
        pdf_bytes: bytes,
        filename: str,
    ) -> None:
        """Send a monthly report PDF via email.

        Args:
            to_email: Recipient email address.
            user_name: User's display name (for the greeting).
            month_name: e.g. "Липень 2026" — used in subject.
            pdf_bytes: The generated PDF as raw bytes.
            filename: Attachment filename, e.g. "mono-varta-2026-07.pdf".

        Raises:
            smtplib.SMTPException: If sending fails.

        Steps:
        1. Build an EmailMessage:
           - Subject: "Mono Varta — Місячний звіт за {month_name}"
           - Body: Brief Ukrainian greeting with user_name.
           - Attach pdf_bytes as application/pdf with filename.
        2. Read SMTP config from current_app.config.
        3. Connect to SMTP server (TLS if configured).
        4. Authenticate with MAIL_USERNAME / MAIL_PASSWORD.
        5. Send the message.
        6. Log success.
        """
        # TODO: implement
        pass
