from src.database import db
from datetime import datetime, timezone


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

    accounts = db.relationship("Account", back_populates="user", lazy="selectin", cascade="all, delete-orphan")
    jars = db.relationship("Jar", back_populates="user", lazy="selectin", cascade="all, delete-orphan")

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
