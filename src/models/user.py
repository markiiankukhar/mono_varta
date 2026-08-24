from datetime import UTC, datetime

from src.database import db
from sqlalchemy.ext.hybrid import hybrid_property
from src.utils.encryption import encrypt_token, decrypt_token

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    _monobank_token = db.Column("monobank_token", db.String(500), unique=True, nullable=False)
    client_id = db.Column(db.String(50), unique=True, nullable=True)
    # Webhook fields for Monobank callback registration
    monobank_webhook_verified = db.Column(db.Boolean, nullable=True, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    accounts = db.relationship("Account", back_populates="user", lazy="selectin", cascade="all, delete-orphan")
    jars = db.relationship("Jar", back_populates="user", lazy="selectin", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        # Extract monobank_token before passing to SQLAlchemy's default init
        monobank_token = kwargs.pop("monobank_token", None)
        super().__init__(**kwargs)
        if monobank_token is not None:
            self.monobank_token = monobank_token

    def to_dict(self, include_relations: bool = False) -> dict:
        data = {
            "id": self.id,
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
        }
        if include_relations:
            data["accounts"] = [acc.to_dict() for acc in self.accounts]
            data["jars"] = [jar.to_dict() for jar in self.jars]
        return data

    def __repr__(self):
        return f"<User {self.id}: {self.email}>"

    # TODO [monobank-token]: monobank_token is stored as plain text.
    # Why: If your database is compromised (SQL injection, leaked backup, stolen disk),
    # the attacker gets all Monobank API tokens and can access users' bank data.
    #
    # Solution: Encrypt the token before storing, decrypt when reading.
    # Use the `cryptography` library (pip install cryptography / add to pyproject.toml).
    #
    # ─── Step 1: Generate an encryption key (do this ONCE, store in env var) ───
    #
    # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # → produces something like: "gAAAAABhK2..." (store this in ENCRYPTION_KEY env var)
    #
    # ─── Step 2: Create a helper module (src/utils/encryption.py) ───
    #
    # from cryptography.fernet import Fernet
    # from flask import current_app
    #
    # def get_fernet() -> Fernet:
    #     """Get Fernet cipher from app config."""
    #     key = current_app.config["ENCRYPTION_KEY"]
    #     if not key:
    #         raise RuntimeError("ENCRYPTION_KEY is not configured")
    #     return Fernet(key.encode() if isinstance(key, str) else key)
    #
    # def encrypt_token(plain_token: str) -> str:
    #     """Encrypt a token for safe storage in DB."""
    #     f = get_fernet()
    #     return f.encrypt(plain_token.encode()).decode()
    #
    # def decrypt_token(encrypted_token: str) -> str:
    #     """Decrypt a token from DB for API calls."""
    #     f = get_fernet()
    #     return f.decrypt(encrypted_token.encode()).decode()
    #
    # ─── Step 3: Use in your service/route when creating a user ───
    #
    # from src.utils.encryption import encrypt_token, decrypt_token
    #
    # # When SAVING to DB:
    # user = User(
    #     email=email,
    #     monobank_token=encrypt_token(raw_token),  # encrypted string stored
    #     ...
    # )
    #
    # # When READING for API call:
    # plain_token = decrypt_token(user.monobank_token)
    # client_data = fetch_client_info(plain_token)
    #
    # ─── Step 4 (optional): Use SQLAlchemy hybrid property for transparent encrypt/decrypt ───
    #
    # from sqlalchemy.ext.hybrid import hybrid_property
    #
    # class User(db.Model):
    #     _monobank_token = db.Column("monobank_token", db.String(500), unique=True, nullable=False)
    #
    #     @hybrid_property
    #     def monobank_token(self) -> str:
    #         """Decrypt token on read."""
    #         return decrypt_token(self._monobank_token)
    #
    #     @monobank_token.setter
    #     def monobank_token(self, value: str):
    #         """Encrypt token on write."""
    #         self._monobank_token = encrypt_token(value)
    #
    # # With this approach, the rest of your code doesn't change at all!
    # # user.monobank_token = "raw_token"  → auto-encrypted on save
    # # token = user.monobank_token        → auto-decrypted on read
    #
    # Note: Column size changes from 255 to ~500 because encrypted text is longer than original.

    @hybrid_property
    def monobank_token(self) -> str:
        """Decrypt token on read."""
        return decrypt_token(self._monobank_token)

    @monobank_token.setter
    def monobank_token(self, value: str):
        """Encrypt token on write."""
        self._monobank_token = encrypt_token(value)
