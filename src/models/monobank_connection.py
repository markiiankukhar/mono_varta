"""MonobankConnection model — stores Monobank-specific credentials for a user.

This is a metadata table: it holds the user's Monobank token, client ID,
and webhook state. Accounts and Jars remain linked to User directly.
"""

from datetime import UTC, datetime

from src.database import db
from src.utils.encryption import encrypt_token, decrypt_token
from sqlalchemy.ext.hybrid import hybrid_property


class MonobankConnection(db.Model):
    __tablename__ = "monobank_connections"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)

    # Monobank personal API token
    #  [monobank-security]: Token is stored as plain text — encrypt at rest.
    #
    # Why: If your database is compromised (SQL injection, leaked backup, stolen disk),
    # the attacker gets all Monobank API tokens and can access users' bank data.
    #
    # Solution: Encrypt the token before storing, decrypt when reading.
    # Use the `cryptography` library (Fernet symmetric encryption).
    #
    # ─── Step 1: Install dependency ───
    #
    #   uv add cryptography
    #
    # ─── Step 2: Generate an encryption key (do this ONCE, store in .env) ───
    #
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    #   → produces something like: "gAAAAABhK2..." (add to .env as ENCRYPTION_KEY)
    #
    # ─── Step 3: Add ENCRYPTION_KEY to config ───
    #
    #   # src/config.py
    #   ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY")
    #
    #   # .env.example
    #   ENCRYPTION_KEY=change-me-generate-with-fernet
    #
    # ─── Step 4: Create helper module (src/utils/encryption.py) ───
    #
    #   from cryptography.fernet import Fernet
    #   from flask import current_app
    #
    #   def get_fernet() -> Fernet:
    #       """Get Fernet cipher from app config."""
    #       key = current_app.config["ENCRYPTION_KEY"]
    #       if not key:
    #           raise RuntimeError("ENCRYPTION_KEY is not configured")
    #       return Fernet(key.encode() if isinstance(key, str) else key)
    #
    #   def encrypt_token(plain_token: str) -> str:
    #       """Encrypt a token for safe storage in DB."""
    #       f = get_fernet()
    #       return f.encrypt(plain_token.encode()).decode()
    #
    #   def decrypt_token(encrypted_token: str) -> str:
    #       """Decrypt a token from DB for API calls."""
    #       f = get_fernet()
    #       return f.decrypt(encrypted_token.encode()).decode()
    #
    # ─── Step 5: Use in MonobankConnection with SQLAlchemy hybrid_property ───
    #
    #   from sqlalchemy.ext.hybrid import hybrid_property
    #   from src.utils.encryption import encrypt_token, decrypt_token
    #
    #   class MonobankConnection(db.Model):
    #       _token = db.Column("token", db.String(500), nullable=False)
    #
    #       @hybrid_property
    #       def token(self) -> str:
    #           """Decrypt token on read."""
    #           return decrypt_token(self._token)
    #
    #       @token.setter
    #       def token(self, value: str):
    #           """Encrypt token on write."""
    #           self._token = encrypt_token(value)
    #
    #   # With this approach, the rest of your code doesn't change at all!
    #   # mono_conn.token = "raw_token"  → auto-encrypted on save
    #   # token = mono_conn.token        → auto-decrypted on read
    #
    # ─── Step 6: Update existing tokens (one-time migration script) ───
    #
    #   # scripts/encrypt_existing_tokens.py
    #   from src import create_app
    #   from src.database import db
    #   from src.utils.encryption import encrypt_token
    #   from src.models.monobank_connection import MonobankConnection
    #
    #   app = create_app()
    #   with app.app_context():
    #       for conn in MonobankConnection.query.all():
    #           conn._token = encrypt_token(conn._token)  # encrypt plain → cipher
    #       db.session.commit()
    #
    # Note: Column size is already 500 to accommodate encrypted text (longer than original).
    _token = db.Column("token", db.String(500), nullable=False)

    def __init__(self, **kwargs):
        # Якщо передали 'token', присвоюємо його через setter (щоб спрацював encrypt_token)
        token = kwargs.pop("token", None)
        super().__init__(**kwargs)
        if token is not None:
            self.token = token

    @hybrid_property
    def token(self) -> str:
        """Decrypt token on read."""
        return decrypt_token(self._token)

    @token.setter
    def token(self, value: str):
        """Encrypt token on write."""
        self._token = encrypt_token(value)

    # Monobank clientId (returned from /personal/client-info)
    client_id = db.Column(db.String(100), nullable=True)

    # Whether we successfully registered a webhook for this connection
    webhook_verified = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # One-to-one relationship back to User
    user = db.relationship("User", back_populates="monobank_connection")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "client_id": self.client_id,
            "webhook_verified": self.webhook_verified,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<MonobankConnection {self.id} for user {self.user_id}>"
