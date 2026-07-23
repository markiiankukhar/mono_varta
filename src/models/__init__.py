# Import models here so Alembic/Flask-Migrate can detect them.
from src.models.transaction import Transaction  # noqa: F401
from src.models.user import User  # noqa: F401
from src.models.jar import Jar # noqa: F401
from src.models.account import Account # noqa: F401