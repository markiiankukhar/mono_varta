from datetime import UTC, datetime

from src.database import db

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=True)
    last_name = db.Column(db.String(100), nullable=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))
    # Relationships
    monobank_connection = db.relationship(
        "MonobankConnection", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    accounts = db.relationship("Account", back_populates="user", lazy="selectin", cascade="all, delete-orphan")
    jars = db.relationship("Jar", back_populates="user", lazy="selectin", cascade="all, delete-orphan")

    # ─── Password hashing ────────────────────────────────────────────────────────
    # Uses flask-bcrypt for secure one-way password hashing.
    #
    # Prerequisites:
    #   1. Install: uv add flask-bcrypt
    #   2. Initialize in src/__init__.py:
    #      from flask_bcrypt import Bcrypt
    #      bcrypt = Bcrypt()
    #      bcrypt.init_app(app)
    #   3. Import in this file:
    #      from src import bcrypt
    #
    # Why bcrypt?
    #   - Designed for passwords (intentionally slow, resistant to brute force)
    #   - Automatic salt generation (no need to manage salts separately)
    #   - Industry standard, audited, time-tested
    # ───────────────────────────────────────────────────────────────────────────────

    def set_password(self, password: str) -> None:
        """Hash and store the password.

        Steps to implement:
            1. Import bcrypt instance: from src import bcrypt
            2. Generate hash: self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
               - bcrypt.generate_password_hash() returns bytes, decode to str for DB storage
               - Salt is embedded in the hash automatically (no separate salt column needed)
            3. That's it — the hash is stored in self.password_hash column
        """

        from src import bcrypt
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")


    def check_password(self, password: str) -> bool:
        """Verify a candidate password against the stored hash.

        Steps to implement:
            1. Import bcrypt instance: from src import bcrypt
            2. Guard: if self.password_hash is None, return False
               (user registered via OAuth or has no password yet)
            3. Compare: return bcrypt.check_password_hash(self.password_hash, password)
               - Extracts salt from stored hash, re-hashes candidate, compares
               - Returns True if match, False otherwise
               - Constant-time comparison (prevents timing attacks)
        """
        from src import bcrypt
        if not self.password_hash:
            return False
        return bcrypt.check_password_hash(self.password_hash, password)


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
            if self.monobank_connection:
                data["monobank_connection"] = self.monobank_connection.to_dict()
        return data

    def __repr__(self):
        return f"<User {self.id}: {self.email}>"


