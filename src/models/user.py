from src.database import db
from datetime import datetime, timezone

# TODO [BUG]: datetime.utcnow is deprecated since Python 3.12.
# Why: datetime.utcnow() returns a "naive" datetime (without timezone info).
# This causes bugs when comparing with timezone-aware datetimes.
# Python 3.12+ officially deprecates it. Use datetime.now(timezone.utc) instead.
# Fixed below — but make sure all model files use the same approach.


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    monobank_token = db.Column(db.String(255), unique=True, nullable=False)
    client_id = db.Column(db.String(50), unique=True, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


    # TODO [IMPROVEMENT]: Add db.relationship() to connect User with Account, Jar models.
    # Why: Without relationships, every time you need user's accounts you must write a separate query
    # (like Account.query.filter_by(user_id=user.id).all()). This leads to N+1 queries and repetitive code.
    # With relationships, you can do user.accounts and SQLAlchemy handles the join automatically.
    # See models/account.py for detailed explanation of all parameters (lazy, cascade, back_populates).
    #
    accounts = db.relationship("Account", back_populates="user", lazy="selectin", cascade="all, delete-orphan")
    jars = db.relationship("Jar", back_populates="user", lazy="selectin", cascade="all, delete-orphan")

    # TODO [STYLE]: Add __repr__ method for better debugging.
    # Why: When you print a User object (in logs, debugger, shell), you see something like
    # <User 3> instead of <src.models.user.User object at 0x7f...> which tells you nothing.
    #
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

    # !TODO [SECURITY]: monobank_token is stored as plain text.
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
