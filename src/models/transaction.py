# TODO: 2. create transaction table

# class Transaction(db.Model)

from src.database import db


class Transaction(db.Model):
    __tablename__ = 'transactions'

    # Primary Key
    transaction_id = db.Column(db.String(50), primary_key=True)

    # ForeignKey
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    op_time = db.Column(db.Integer, nullable=False)  # integer (Unix timestamp)
    description = db.Column(db.Text)  # text
    mcc = db.Column(db.Integer)  # integer
    original_mcc = db.Column(db.Integer)  # integer
    amount = db.Column(db.BigInteger, nullable=False)  # bigint (копійки)
    operation_amount = db.Column(db.BigInteger)  # bigint
    currency_code = db.Column(db.Integer)  # integer


# TODO: 3. run migration using alembic
