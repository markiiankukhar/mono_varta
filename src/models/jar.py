# TODO: 1 - create jar model
from src.database import db
from datetime import datetime


class Jar(db.Model):
    __tablename__ = 'jars'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    jar_id = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    currency_code = db.Column(db.Integer, nullable=False)
    balance = db.Column(db.BigInteger, nullable=False)
    goal = db.Column(db.BigInteger, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Унікальність jar_id у межах одного користувача
    __table_args__ = (
        db.UniqueConstraint('user_id', 'jar_id', name='uq_user_jar_id'),
    )