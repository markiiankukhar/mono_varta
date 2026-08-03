from src.database import db
from datetime import datetime, timezone


class Account(db.Model):
    __tablename__ = 'accounts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete="CASCADE"), nullable=False)
    account_id = db.Column(db.String(50), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    currency_code = db.Column(db.Integer, nullable=False)
    iban = db.Column(db.String(34), nullable=True)
    balance = db.Column(db.BigInteger, nullable=False)
    credit_limit = db.Column(db.BigInteger, nullable=True)
    cashback_type = db.Column(db.String(20), nullable=True)
    masked_pan = db.Column(db.JSON, nullable=True)
    last_sync_time = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="accounts")
    transactions = db.relationship(
        "Transaction",
        back_populates="account",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        db.UniqueConstraint('user_id', 'account_id', name='uq_user_account_id'),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "account_id": self.account_id,
            "type": self.type,
            "currency_code": self.currency_code,
            "iban": self.iban,
            "balance": self.balance,
            "credit_limit": self.credit_limit,
            "cashback_type": self.cashback_type,
            "masked_pan": self.masked_pan,
            "last_sync_time": self.last_sync_time.isoformat() if self.last_sync_time else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<Account {self.id}: {self.account_id}>"
