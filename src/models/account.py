# TODO: 1 - create account model
from src.database import db
from datetime import datetime


class Account(db.Model):
    __tablename__ = 'accounts'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    account_id = db.Column(db.String(50), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    currency_code = db.Column(db.Integer, nullable=False)
    iban = db.Column(db.String(34), nullable=True)  # NOT NULL немає, може бути порожнім
    balance = db.Column(db.BigInteger, nullable=False) 
    credit_limit = db.Column(db.BigInteger, nullable=True)
    cashback_type = db.Column(db.String(20), nullable=True)
    masked_pan = db.Column(db.JSON, nullable=True)  # Масив маскованих карт у форматі JSON

    last_sync_time = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Обмеження унікальності: пара user_id + account_id має бути унікальною
    __table_args__ = (
        db.UniqueConstraint('user_id', 'account_id', name='uq_user_account_id'),
    )