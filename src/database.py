from flask_sqlalchemy import SQLAlchemy

# TODO [IMPROVEMENT]: Configure engine options for production reliability.
# Why: Default SQLAlchemy settings don't handle database disconnections well.
# In production, you want connection pooling, timeouts, and pre-ping to detect dead connections.
# Example:
#
# db = SQLAlchemy(engine_options={
#     "pool_pre_ping": True,       # Test connection before using it (avoids "connection closed" errors)
#     "pool_recycle": 300,         # Recycle connections every 5 min (prevents stale connections)
#     "pool_size": 5,              # Max connections in pool
#     "max_overflow": 10,          # Extra connections allowed when pool is full
# })
#
# For SQLite this doesn't matter much, but when you switch to PostgreSQL in production — it's critical.

db = SQLAlchemy()
