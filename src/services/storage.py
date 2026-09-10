"""MinIO (S3-compatible) storage service.

Uploads report PDFs to MinIO and returns the accessible URL.
"""

import logging
from io import BytesIO
from minio import Minio
from flask import current_app

logger = logging.getLogger(__name__)


class StorageService:
    """MinIO client wrapper for uploading report PDFs.

    Configuration (read from Flask app.config):
        MINIO_ENDPOINT    — Host:port (default: minio:9000)
        MINIO_ACCESS_KEY  — Access key (default: minioadmin)
        MINIO_SECRET_KEY  — Secret key (default: minioadmin)
        MINIO_SECURE      — Use HTTPS (default: False)
        MINIO_BUCKET      — Bucket name (default: reports)

    Usage:
        service = StorageService()
        url = service.upload_pdf(user_id=1, year=2026, month=7, pdf_bytes=b"...")
        # url → "http://minio:9000/reports/1/2026-07.pdf"
    """

    def _get_client(self):
        """Create and return a Minio client instance.

        Steps:
        1. Import minio.Minio.
        2. Read MINIO_ENDPOINT, MINIO_ACCESS_KEY, MINIO_SECRET_KEY, MINIO_SECURE from config.
        3. Return Minio(endpoint, access_key, secret_key, secure).
        """
        # TODO: implement
        # from minio import Minio
        # return Minio(
        #     current_app.config["MINIO_ENDPOINT"],
        #     access_key=current_app.config["MINIO_ACCESS_KEY"],
        #     secret_key=current_app.config["MINIO_SECRET_KEY"],
        #     secure=current_app.config["MINIO_SECURE"],
        # )
        return Minio(
            current_app.config["MINIO_ENDPOINT"],
            access_key=current_app.config["MINIO_ACCESS_KEY"],
            secret_key=current_app.config["MINIO_SECRET_KEY"],
            secure=current_app.config["MINIO_SECURE"],
        )

    def _ensure_bucket(self, client, bucket: str) -> None:
        """Create the bucket if it doesn't exist.

        Steps:
        1. Call client.bucket_exists(bucket).
        2. If False → client.make_bucket(bucket).
        """
        # : implement
        """Create the bucket if it doesn't exist."""
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            logger.info("Створено новий бакет MinIO: %s", bucket)

    def upload_pdf(self, user_id: int, year: int, month: int, pdf_bytes: bytes) -> str:
        """Upload a monthly report PDF to MinIO.

        Args:
            user_id: Owner's PK.
            year, month: Report period.
            pdf_bytes: The rendered PDF content.

        Returns:
            The object URL, e.g. "http://minio:9000/reports/1/2026-07.pdf"

        Steps:
        1. Get MinIO client via _get_client().
        2. Determine bucket name from config (MINIO_BUCKET).
        3. Call _ensure_bucket().
        4. Build object name: f"{user_id}/{year}-{month:02d}.pdf"
        5. Upload:
           client.put_object(
               bucket, object_name, BytesIO(pdf_bytes), len(pdf_bytes),
               content_type="application/pdf"
           )
        6. Build and return the URL:
           f"http://{endpoint}/{bucket}/{object_name}"
        7. Log success.
        """
        # TODO: implement
        # 1. Отримуємо клієнт MinIO
        client = self._get_client()

        # 2. Визначаємо назву бакета та ендпоінт з конфігу
        bucket = current_app.config.get("MINIO_BUCKET", "reports")
        endpoint = current_app.config.get("MINIO_ENDPOINT", "minio:9000")

        # 3. Перевіряємо та створюємо бакет за потреби
        self._ensure_bucket(client, bucket)

        # 4. Формуємо назву об'єкта (наприклад, "1/2026-07.pdf")
        object_name = f"{user_id}/{year}-{month:02d}.pdf"

        # 5. Завантажуємо файл у MinIO
        client.put_object(
            bucket,
            object_name,
            BytesIO(pdf_bytes),
            len(pdf_bytes),
            content_type="application/pdf",
        )

        # 6. Будуємо URL-адресу
        url = f"http://{endpoint}/{bucket}/{object_name}"

        # 7. Логуємо успіх та повертаємо URL
        logger.info("Uploaded report PDF to %s", url)
        return url