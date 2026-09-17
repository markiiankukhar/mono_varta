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
        """Send a monthly report PDF via email."""
        # 1. Читаємо налаштування з Flask app.config (з дефолтними значеннями)
        config = current_app.config
        smtp_server = config.get("MAIL_SERVER", "smtp.gmail.com")
        smtp_port = int(config.get("MAIL_PORT", 587))
        use_tls = config.get("MAIL_USE_TLS", True)
        username = config.get("MAIL_USERNAME")
        password = config.get("MAIL_PASSWORD")
        sender = config.get("MAIL_DEFAULT_SENDER", username)

        # 2. Формуємо лист (EmailMessage)
        msg = EmailMessage()
        msg["Subject"] = f"Mono Varta — Місячний звіт за {month_name}"
        msg["From"] = sender
        msg["To"] = to_email

        body = (
            f"Вітаємо, {user_name}!\n\n"
            f"Ваш фінансовий звіт сервісу Mono Varta за {month_name} готовий.\n"
            f"Детальний аналіз витрат та аналітика знаходяться у прикріпленому PDF-файлі.\n\n"
            f"З повагою,\n"
            f"Команда Mono Varta"
        )
        msg.set_content(body)

        # Додаємо PDF-файл як вкладення
        msg.add_attachment(
            pdf_bytes,
            maintype="application",
            subtype="pdf",
            filename=filename,
        )

        # 3. Підключаємося до SMTP та відправляємо лист
        try:
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                if use_tls:
                    server.starttls()

                if username and password:
                    server.login(username, password)

                server.send_message(msg)

            logger.info("Успішно відправлено звіт для %s на %s", user_name, to_email)

        except smtplib.SMTPException as e:
            logger.error("Помилка при відправці пошти на %s: %s", to_email, str(e))
            raise
