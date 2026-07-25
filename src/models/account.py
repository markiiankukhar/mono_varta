from src.database import db
from datetime import datetime, timezone


class Account(db.Model):
    __tablename__ = 'accounts'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    account_id = db.Column(db.String(50), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    currency_code = db.Column(db.Integer, nullable=False)
    iban = db.Column(db.String(34), nullable=True)
    balance = db.Column(db.BigInteger, nullable=False)
    credit_limit = db.Column(db.BigInteger, nullable=True)
    cashback_type = db.Column(db.String(20), nullable=True)
    masked_pan = db.Column(db.JSON, nullable=True)

    last_sync_time = db.Column(db.DateTime, nullable=True)

    # TODO [BUG]: datetime.utcnow is deprecated — use lambda: datetime.now(timezone.utc)
    # (Same fix as in user.py — see explanation there)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # TODO [IMPROVEMENT]: Add relationships with these parameters explained:
    #
    # ─── back_populates vs backref ───
    # back_populates="user" — tells SQLAlchemy that Account.user and User.accounts are TWO SIDES
    # of the same relationship. You define BOTH sides explicitly (in Account AND in User).
    # This is preferred over backref because it's explicit and easier to read.
    #
    # backref="accounts" — the OLD way. You define only ONE side, and SQLAlchemy auto-creates
    # the other side. Works, but less readable — you can't see the relationship in the other model.
    #
    # ─── lazy parameter (HOW related objects are loaded) ───
    # lazy="select" (default) — Loads related objects with a separate SELECT query when you
    #     first access them (e.g., account.transactions triggers a query).
    #     Good for: simple cases, when you don't always need the related objects.
    #
    # lazy="joined" — Loads related objects immediately via SQL JOIN when the parent is loaded.
    #     Good for: when you ALWAYS need the related data (e.g., always show account with user).
    #     Bad for: large related collections (1000 transactions JOINed = slow).
    #
    # lazy="subquery" — Like joined, but uses a subquery instead of JOIN.
    #     Good for: when JOIN produces too many rows (many-to-many relationships).
    #
    # lazy="dynamic" — Returns a Query object instead of a list. Allows further filtering.
    #     Good for: large collections where you need pagination/filtering.
    #     Example: account.transactions.filter_by(mcc=5411).limit(10).all()
    #
    # lazy="selectin" — Loads related objects in a single SELECT ... WHERE id IN (...) query.
    #     Good for: loading collections for MULTIPLE parents efficiently (avoids N+1).
    #     Example: loading transactions for all 5 accounts in one query.
    #
    # ─── cascade parameter (WHAT happens to children when parent changes) ───
    # cascade="all, delete-orphan" means:
    #   - "save-update": When you add an Account to user.accounts, it's auto-added to session
    #   - "merge": When you merge a User, their accounts are merged too
    #   - "delete": When you DELETE a User, all their Accounts are deleted automatically
    #   - "delete-orphan": If you REMOVE an account from user.accounts list, it gets deleted
    #                       (not just unlinked — actually deleted from DB)
    #
    # Without cascade: you must manually delete all accounts before deleting user (what you do now
    # in routes/user.py delete_user function — 10+ lines of manual cleanup code).
    #
    # With cascade: just db.session.delete(user) and all accounts+transactions are cleaned up.
    #
    # ─── Full example for this model: ───
    #
    # # Back to parent (many-to-one):
    # user = db.relationship("User", back_populates="accounts")
    #
    # # Forward to children (one-to-many):
    # transactions = db.relationship(
    #     "Transaction",
    #     back_populates="account",
    #     lazy="dynamic",              # Return query object (paginate/filter 1000s of transactions)
    #     cascade="all, delete-orphan" # Auto-delete transactions when account is deleted
    # )
    #
    # Then in User model:
    # accounts = db.relationship("Account", back_populates="user",
    #                            lazy="selectin",            # Efficiently load for multiple users
    #                            cascade="all, delete-orphan")

    # TODO [IMPROVEMENT]: Add ondelete="CASCADE" to the ForeignKey.
    # Why: Right now if you delete a User directly in the database (e.g., via SQL or admin panel),
    # orphan accounts remain. ondelete="CASCADE" tells the DATABASE (not just SQLAlchemy) to
    # delete accounts when their user is deleted. Defense in depth.
    #
    # user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete="CASCADE"), nullable=False)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'account_id', name='uq_user_account_id'),
    )
