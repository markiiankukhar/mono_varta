from src.database import db
from datetime import datetime, timezone


class Jar(db.Model):
    __tablename__ = 'jars'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
    # TODO [IMPROVEMENT]: Add ondelete="CASCADE" — same reason as in Account model.
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete="CASCADE"), nullable=False)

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
    user = db.relationship("User", back_populates="jars")

    @property
    def is_goal_completed(self) -> bool:
        goal = self.goal or 0
        balance = self.balance or 0
        return balance >= goal if goal > 0 else False

    @property
    def goal_progress_percent(self) -> float:
        goal = self.goal or 0
        balance = self.balance or 0
        return round((balance / goal) * 100, 2) if goal > 0 else 0.0

    @property
    def goal_leftover(self) -> int:
        goal = self.goal or 0
        balance = self.balance or 0
        return max(0, goal - balance) if goal > 0 else 0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "jar_id": self.jar_id,
            "title": self.title,
            "description": self.description,
            "currency_code": self.currency_code,
            "balance": self.balance or 0,
            "goal": self.goal or 0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f"<Jar {self.id}: {self.title}>"

    __table_args__ = (
        db.UniqueConstraint('user_id', 'jar_id', name='uq_user_jar_id'),
    )
