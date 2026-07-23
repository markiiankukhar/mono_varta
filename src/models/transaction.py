# TODO: 1 - create transaction model
from src.database import db
from datetime import datetime


class Transaction(db.Model):
    __tablename__ = 'transactions'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=False)

    transaction_id = db.Column(db.String(100), unique=True, nullable=False)
    amount = db.Column(db.BigInteger, nullable=False)
    original_amount = db.Column(db.BigInteger, nullable=True)
    currency_code = db.Column(db.Integer, nullable=False)
    balance = db.Column(db.BigInteger, nullable=False)
    description = db.Column(db.String(500), nullable=True)
    mcc = db.Column(db.Integer, nullable=True)
    merchant_name = db.Column(db.String(255), nullable=True)
    cashback_amount = db.Column(db.BigInteger, nullable=True)

    # Decimal(5,2) реалізується через db.Numeric
    commission_rate = db.Column(db.Numeric(precision=5, scale=2), nullable=True)

    hold = db.Column(db.Boolean, nullable=False, default=False)
    comment = db.Column(db.String(500), nullable=True)
    receipt_id = db.Column(db.String(50), nullable=True)
    invoice_id = db.Column(db.String(50), nullable=True)
    counter_edrpou = db.Column(db.String(50), nullable=True)
    counter_iban = db.Column(db.String(34), nullable=True)
    counter_name = db.Column(db.String(255), nullable=True)

    # Мітка часу самої транзакції з банку
    transaction_time = db.Column(db.DateTime, nullable=False)

    # Системні мітки часу створення/оновлення запису в нашій БД
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)