from src.database import db
from datetime import datetime, timezone


class Jar(db.Model):
    __tablename__ = 'jars'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
    # TODO [IMPROVEMENT]: Add ondelete="CASCADE" — same reason as in Account model.
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    jar_id = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    currency_code = db.Column(db.Integer, nullable=False)
    balance = db.Column(db.BigInteger, nullable=False)
    goal = db.Column(db.BigInteger, nullable=True)

    # TODO [BUG]: datetime.utcnow is deprecated — use lambda: datetime.now(timezone.utc)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # TODO [IMPROVEMENT]: Add relationship back to User.
    # user = db.relationship("User", back_populates="jars")

    __table_args__ = (
        db.UniqueConstraint('user_id', 'jar_id', name='uq_user_jar_id'),
    )
