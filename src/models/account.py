from src.database import db
from datetime import datetime, timezone


class Account(db.Model):
    __tablename__ = 'accounts'

    id = db.Column(db.Integer, primary_key=True)

    # Foreign Key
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

    # TODO [BUG]: datetime.utcnow is deprecated — use lambda: datetime.now(timezone.utc)
    # (Same fix as in user.py — see explanation there)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # TODO [IMPROVEMENT]: Add relationships with these parameters explained:
    user = db.relationship("User", back_populates="accounts")
    transactions = db.relationship(
        "Transaction",
        back_populates="account",
        lazy="dynamic",
        cascade="all, delete-orphan",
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
            # Форматування дат у формат ISO 8601
            "last_sync_time": (
                self.last_sync_time.isoformat()
                if self.last_sync_time
                else None
            ),
            "created_at": (
                self.created_at.isoformat() if self.created_at else None
            ),
            "updated_at": (
                self.updated_at.isoformat() if self.updated_at else None
            ),
        }
    # ─── back_populates vs backref ───
    # back_populates="user" — tells SQLAlchemy that Account.user and User.accounts are TWO SIDES
    # of the same relationship. You define BOTH sides explicitly (in Account AND in User).
    # This is preferred over backref because it's explicit and easier to read.
    #
    # backref="accounts" — the OLD way. You define only ONE side, and SQLAlchemy auto-creates
    # the other side. Works, but less readable — you can't see the relationship in the other model.
    #
    # ═══════════════════════════════════════════════════════════════════════════════
    # ─── lazy parameter (HOW related objects are loaded) ───
    # ═══════════════════════════════════════════════════════════════════════════════
    #
    # lazy="select" (default) — Loads related objects with a SEPARATE SELECT when you first
    #     access them. Nothing happens until you touch the attribute.
    #
    #     Python: account = Account.query.get(1)  # only loads account
    #             print(account.transactions)      # NOW triggers a second query
    #
    #     Raw SQL (what SQLAlchemy generates):
    #       -- Step 1: load the account
    #       SELECT * FROM accounts WHERE accounts.id = 1;
    #
    #       -- Step 2 (ONLY when you access .transactions):
    #       SELECT * FROM transactions WHERE transactions.account_id = 1;
    #
    #     Problem (N+1): If you load 100 accounts and loop through them:
    #       for acc in accounts:
    #           print(acc.transactions)  # 100 SEPARATE queries! One per account.
    #       -- Query 1: SELECT * FROM accounts;
    #       -- Query 2: SELECT * FROM transactions WHERE account_id = 1;
    #       -- Query 3: SELECT * FROM transactions WHERE account_id = 2;
    #       -- ... 98 more queries ...
    #
    # ───────────────────────────────────────────────────────────────────────────────
    #
    # lazy="joined" — Loads related objects immediately via SQL JOIN.
    #     Everything comes in ONE query.
    #
    #     Python: account = Account.query.get(1)       # transactions already loaded!
    #             print(account.transactions)           # no additional query
    #
    #     Raw SQL:
    #       SELECT accounts.*, transactions.*
    #       FROM accounts
    #       LEFT OUTER JOIN transactions ON transactions.account_id = accounts.id
    #       WHERE accounts.id = 1;
    #
    #     Problem: If account has 5000 transactions, this JOIN produces 5000 rows
    #     where account data is duplicated in each row = wasteful memory + slow.
    #
    # ───────────────────────────────────────────────────────────────────────────────
    #
    # lazy="subquery" — Like joined, but uses a subquery. Avoids row duplication.
    #
    #     Python: accounts = Account.query.filter_by(user_id=1).all()
    #             # transactions for ALL loaded accounts are fetched in one go
    #
    #     Raw SQL:
    #       -- Step 1: load accounts
    #       SELECT * FROM accounts WHERE accounts.user_id = 1;
    #
    #       -- Step 2 (automatic, uses subquery):
    #       SELECT * FROM transactions
    #       WHERE transactions.account_id IN (
    #           SELECT accounts.id FROM accounts WHERE accounts.user_id = 1
    #       );
    #
    #     WHY this avoids row duplication (the problem with "joined"):
    #
    #       With lazy="joined", you get ONE query with a LEFT JOIN:
    #         SELECT accounts.id, accounts.balance, transactions.id, transactions.amount
    #         FROM accounts
    #         LEFT JOIN transactions ON transactions.account_id = accounts.id
    #         WHERE accounts.user_id = 1;
    #
    #       The result set DUPLICATES account data in every row:
    #         account.id | balance | txn.id | txn.amount
    #         -----------|---------|--------|----------
    #             1      |  50000  |   10   |   -200
    #             1      |  50000  |   11   |   -500    ← account data duplicated!
    #             1      |  50000  |   12   |  +1000    ← again!
    #             2      |  12000  |   13   |   -100
    #             2      |  12000  |   14   |   -350    ← duplicated!
    #
    #       If account 1 has 5000 transactions → 5000 rows where id=1, balance=50000
    #       is repeated. Wasted bandwidth + memory.
    #
    #       With lazy="subquery", you get TWO SEPARATE clean result sets:
    #         Result 1 (accounts): 2 rows, no duplication
    #         Result 2 (transactions): 5000 rows, but NO account columns repeated
    #       SQLAlchemy stitches them together in Python.
    #
    # ───────────────────────────────────────────────────────────────────────────────
    #
    # lazy="selectin" — Loads related objects via SELECT ... WHERE id IN (...).
    #     Most efficient for loading collections for MULTIPLE parents.
    #
    #     Python: accounts = Account.query.filter_by(user_id=1).all()
    #             # SQLAlchemy collects all account IDs and does ONE query
    #
    #     Raw SQL:
    #       -- Step 1: load accounts
    #       SELECT * FROM accounts WHERE accounts.user_id = 1;
    #       -- Result: accounts with id = 1, 2, 3, 4, 5
    #
    #       -- Step 2 (automatic):
    #       SELECT * FROM transactions
    #       WHERE transactions.account_id IN (1, 2, 3, 4, 5);
    #
    #     Why better than subquery: simpler query plan, works with LIMIT/OFFSET,
    #     the IN list is explicit (no nested subquery for the DB to optimize).
    #
    #     WHY selectin is more efficient than "joined" for multiple parents:
    #
    #       lazy="joined" for 5 accounts with 1000 txns each:
    #         SELECT accounts.*, transactions.*
    #         FROM accounts
    #         LEFT JOIN transactions ON transactions.account_id = accounts.id
    #         WHERE accounts.user_id = 1;
    #         -- Result: 5000 rows! Account data repeated in every row.
    #         -- Can't use LIMIT/OFFSET on accounts (LIMIT applies to the JOIN result,
    #         --   so LIMIT 5 gives you 5 rows = 5 transactions of account #1, not 5 accounts!)
    #         -- DB must plan a complex JOIN optimization.
    #
    #       lazy="selectin" for the same data:
    #         -- Query 1: clean parent query (LIMIT/OFFSET works correctly!)
    #         SELECT * FROM accounts WHERE user_id = 1 LIMIT 5 OFFSET 0;
    #         -- Result: 5 rows, 5 accounts. Pagination works!
    #
    #         -- Query 2: batch load children
    #         SELECT * FROM transactions WHERE account_id IN (1, 2, 3, 4, 5);
    #         -- Result: 5000 rows, but ONLY transaction columns (no account duplication)
    #
    #       Summary — selectin wins because:
    #         ✓ No row duplication (each query returns only its own columns)
    #         ✓ LIMIT/OFFSET works on parent query (pagination-friendly)
    #         ✓ Simpler query plan (index lookup on account_id IN (...), no JOIN)
    #         ✓ Predictable: always 2 queries, regardless of data shape
    #
    # ───────────────────────────────────────────────────────────────────────────────
    #
    # lazy="dynamic" — Returns a Query object instead of a list.
    #     You can chain filters, paginate, count — without loading ALL rows.
    #
    #     Python: account.transactions                            # <Query object>
    #             account.transactions.filter_by(mcc=5411).all()  # only grocery
    #             account.transactions.count()                     # COUNT query
    #             account.transactions.limit(10).offset(20).all() # pagination
    #
    #     Raw SQL (each call generates its own query):
    #       -- account.transactions.filter_by(mcc=5411).limit(10).all()
    #       SELECT * FROM transactions
    #       WHERE transactions.account_id = 1
    #         AND transactions.mcc = 5411
    #       LIMIT 10;
    #
    #       -- account.transactions.count()
    #       SELECT COUNT(*) FROM transactions WHERE transactions.account_id = 1;
    #
    #     Best for: large collections (thousands of transactions per account).
    #     Note: deprecated in SQLAlchemy 2.0, use lazy="write_only" or explicit queries.
    #
    #     KEY DIFFERENCE: dynamic vs select:
    #
    #       lazy="select":
    #         account.transactions
    #         # → [Transaction, Transaction, ... 5000 objects loaded into RAM immediately]
    #         # You get a Python LIST. All 5000 rows fetched. Can't filter after.
    #         # SQL: SELECT * FROM transactions WHERE account_id = 1;  (runs NOW, loads ALL)
    #         account.transactions[0:10]  # just slices Python list, all 5000 already in memory
    #
    #       lazy="dynamic":
    #         account.transactions
    #         # → <AppenderQuery object>  (NO SQL executed yet! Nothing in memory!)
    #         # You get a QUERY BUILDER. Build your query, THEN execute.
    #         account.transactions.all()
    #         # SQL: SELECT * FROM transactions WHERE account_id = 1;  (runs only NOW)
    #         account.transactions.filter_by(mcc=5411).limit(10).all()
    #         # SQL: SELECT * FROM transactions WHERE account_id = 1 AND mcc = 5411 LIMIT 10;
    #
    #       Think of it as:
    #         select  = "give me a BAG of all transactions" (can't ask for specific ones after)
    #         dynamic = "give me a SEARCH ENGINE over transactions" (build queries on top)
    #
    #       Use select when: collection is small (account has 5 transactions — just load them)
    #       Use dynamic when: collection is large and you need filter/paginate (50,000 txns)
    #
    # ═══════════════════════════════════════════════════════════════════════════════
    # ─── cascade parameter (WHAT happens to children when parent changes) ───
    # ═══════════════════════════════════════════════════════════════════════════════
    #
    # cascade="all, delete-orphan" means:
    #   - "save-update": When you add an Account to user.accounts, it's auto-added to session
    #   - "merge": When you merge a User, their accounts are merged too
    #   - "delete": When you DELETE a User, all their Accounts are deleted automatically
    #   - "delete-orphan": If you REMOVE an account from user.accounts list, it gets deleted
    #                       (not just unlinked — actually deleted from DB)
    #
    # ─── What happens in raw SQL WITH vs WITHOUT cascade: ───
    #
    # ┌─────────────────────────────────────────────────────────────────────────┐
    # │ WITHOUT cascade (what you have NOW):                                     │
    # │                                                                          │
    # │   Python:                                                                │
    # │     db.session.delete(user)  # ERROR! accounts still reference user_id  │
    # │                                                                          │
    # │   You MUST do manual cleanup first:                                      │
    # │     DELETE FROM transactions WHERE account_id IN                          │
    # │         (SELECT id FROM accounts WHERE user_id = 1);                     │
    # │     DELETE FROM accounts WHERE user_id = 1;                              │
    # │     DELETE FROM users WHERE id = 1;                                      │
    # │                                                                          │
    # │   That's 3 queries you write yourself (this is what routes/user.py does) │
    # └─────────────────────────────────────────────────────────────────────────┘
    #
    # ┌─────────────────────────────────────────────────────────────────────────┐
    # │ WITH cascade="all, delete-orphan":                                       │
    # │                                                                          │
    # │   Python:                                                                │
    # │     db.session.delete(user)  # Just this! SQLAlchemy handles the rest   │
    # │                                                                          │
    # │   SQLAlchemy generates (in order):                                       │
    # │     -- 1. Finds all accounts for this user                               │
    # │     SELECT * FROM accounts WHERE accounts.user_id = 1;                   │
    # │                                                                          │
    # │     -- 2. For each account, finds transactions (cascade goes deeper)     │
    # │     SELECT * FROM transactions WHERE transactions.account_id IN (1,2,3); │
    # │                                                                          │
    # │     -- 3. Deletes children first (bottom-up):                            │
    # │     DELETE FROM transactions WHERE id IN (10, 11, 12, 13, ...);          │
    # │     DELETE FROM accounts WHERE id IN (1, 2, 3);                          │
    # │     DELETE FROM users WHERE id = 1;                                      │
    # └─────────────────────────────────────────────────────────────────────────┘
    #
    # ─── "delete-orphan" specifically — raw SQL example: ───
    #
    #   Python:
    #     user.accounts.remove(account)  # Remove from list (not db.session.delete!)
    #     db.session.commit()
    #
    #   Without delete-orphan:
    #     -- SQLAlchemy just sets FK to NULL (orphan record remains!):
    #     UPDATE accounts SET user_id = NULL WHERE id = 5;
    #
    #   With delete-orphan:
    #     -- SQLAlchemy deletes the orphan entirely:
    #     DELETE FROM transactions WHERE account_id = 5;  -- cascade deeper
    #     DELETE FROM accounts WHERE id = 5;
    #
    # ═══════════════════════════════════════════════════════════════════════════════
    # ─── COMPARISON TABLE: lazy loading strategies ───
    # ═══════════════════════════════════════════════════════════════════════════════
    #
    #  Strategy  | Queries | When to use                  | Avoid when
    #  ----------|---------|------------------------------|---------------------------
    #  select    | N+1     | Rarely access children       | Looping through parents
    #  joined    | 1       | Always need children, few    | Children are many (>100)
    #  subquery  | 2       | Many parents, many children  | Simple single-object load
    #  selectin  | 2       | Many parents, many children  | Already using joined load
    #  dynamic   | 1 each  | Need filtering/pagination    | Need all children at once
    #
    # ═══════════════════════════════════════════════════════════════════════════════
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
    def __repr__(self):
        return f"<Account {self.id}: {self.account_id}>"

    __table_args__ = (
        db.UniqueConstraint('user_id', 'account_id', name='uq_user_account_id'),
    )
