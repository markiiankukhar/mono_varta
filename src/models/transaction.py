from src.database import db
from datetime import datetime, timezone


class Transaction(db.Model):
    __tablename__ = 'transactions'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
    # TODO [IMPROVEMENT]: Add ondelete="CASCADE" so DB auto-deletes transactions when account is removed.
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id', ondelete="CASCADE"), nullable=False)

    transaction_id = db.Column(db.String(100), unique=True, nullable=False)
    amount = db.Column(db.BigInteger, nullable=False)
    original_amount = db.Column(db.BigInteger, nullable=True)
    currency_code = db.Column(db.Integer, nullable=False)
    balance = db.Column(db.BigInteger, nullable=False)
    description = db.Column(db.String(500), nullable=True)
    mcc = db.Column(db.Integer, nullable=True)
    merchant_name = db.Column(db.String(255), nullable=True)
    cashback_amount = db.Column(db.BigInteger, nullable=True)
    commission_rate = db.Column(db.Numeric(precision=5, scale=2), nullable=True)
    hold = db.Column(db.Boolean, nullable=False, default=False)
    comment = db.Column(db.String(500), nullable=True)
    receipt_id = db.Column(db.String(50), nullable=True)
    invoice_id = db.Column(db.String(50), nullable=True)
    counter_edrpou = db.Column(db.String(50), nullable=True)
    counter_iban = db.Column(db.String(34), nullable=True)
    counter_name = db.Column(db.String(255), nullable=True)

    transaction_time = db.Column(db.DateTime, nullable=False)

    # TODO [BUG]: datetime.utcnow is deprecated — use lambda: datetime.now(timezone.utc)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # TODO [IMPROVEMENT]: Add relationship back to Account.
    account = db.relationship("Account", back_populates="transactions")

    # TODO [PERFORMANCE]: Add database indexes on frequently queried columns.
    __table_args__ = (
        db.Index('ix_transactions_account_mcc_time', 'account_id', 'mcc', 'transaction_time'),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "account_id": self.account_id,
            "transaction_id": self.transaction_id,
            "amount": self.amount,
            "original_amount": self.original_amount,
            "currency_code": self.currency_code,
            "balance": self.balance,
            "description": self.description,
            "mcc": self.mcc,
            "merchant_name": self.merchant_name,
            "cashback_amount": self.cashback_amount,
            "commission_rate": float(self.commission_rate) if self.commission_rate is not None else None,
            "hold": self.hold,
            "comment": self.comment,
            "receipt_id": self.receipt_id,
            "invoice_id": self.invoice_id,
            "counter_edrpou": self.counter_edrpou,
            "counter_iban": self.counter_iban,
            "counter_name": self.counter_name,

            "transaction_time": (
                self.transaction_time.isoformat()
                if self.transaction_time
                else None
            ),
            "created_at": (
                self.created_at.isoformat() if self.created_at else None
            ),
            "updated_at": (
                self.updated_at.isoformat() if self.updated_at else None
            ),
        }

    def __repr__(self):
        return f"<Transaction {self.id}: {self.amount}>"