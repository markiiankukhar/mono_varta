"""Factory Boy factories for generating test data.

Each factory corresponds to a SQLAlchemy model and produces realistic test records.
Data formats match real Monobank API responses (IDs, IBANs, currency codes, etc.)

Usage:
    from tests.factories import UserFactory, AccountFactory

    user = UserFactory()                          # Creates and commits a user
    user = UserFactory.build()                    # Builds without saving to DB
    user = UserFactory(email="custom@test.com")   # Override specific fields
    users = UserFactory.create_batch(5)           # Create 5 users at once
"""

from datetime import UTC, datetime

import factory

from src.models import Account, Jar, Transaction, User


class BaseFactory(factory.alchemy.SQLAlchemyModelFactory):
    """Base factory with shared session configuration."""

    class Meta:
        abstract = True
        sqlalchemy_session = None  # Set dynamically via conftest
        sqlalchemy_session_persistence = "commit"


class UserFactory(BaseFactory):
    """Factory for creating User instances.

    Generates Ukrainian-style names and Monobank-like token/clientId formats.
    """

    class Meta:
        model = User

    first_name = factory.Faker("first_name", locale="uk_UA")
    last_name = factory.Faker("last_name", locale="uk_UA")
    email = factory.LazyAttribute(lambda obj: f"{obj.first_name.lower()}.{obj.last_name.lower()}@test.com")
    # Real Monobank tokens are ~44 char base64-like strings
    monobank_token = factory.Sequence(lambda n: f"u3AulkpZFI1lIuGsik6vuPsVWqN7GoWs6o_MO{n:06d}")
    # Real clientId: short alphanumeric string (e.g., "3MSaMMtczs")
    client_id = factory.Sequence(lambda n: f"cl{n:08d}")


class AccountFactory(BaseFactory):
    """Factory for creating Account instances.

    Matches real Monobank account structure:
    - account_id: alphanumeric string (e.g., "kKGVoZuHWzqVoZuH")
    - type: "black", "white", "platinum", "iron", "fop", "eAid"
    - currencyCode: ISO 4217 numeric (980=UAH, 840=USD, 978=EUR)
    - balance/creditLimit: integers in kopiykas (1 UAH = 100)
    - iban: UA + 27 digits
    """

    class Meta:
        model = Account

    user_id = factory.LazyAttribute(lambda obj: obj.user.id if obj.user else None)
    user = factory.SubFactory(UserFactory)
    account_id = factory.Sequence(lambda n: f"kKGVoZuHWzq{n:06d}")
    type = "black"
    currency_code = 980  # UAH
    iban = factory.Sequence(lambda n: f"UA7332200100000262012345{n:05d}")
    balance = 1000000  # 10 000.00 UAH in kopiykas
    credit_limit = 0

    class Params:
        # Usage: AccountFactory(usd=True) → USD account
        usd = factory.Trait(currency_code=840)
        eur = factory.Trait(currency_code=978)
        fop = factory.Trait(type="fop")

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs.pop("user", None)
        return super()._create(model_class, *args, **kwargs)


class JarFactory(BaseFactory):
    """Factory for creating Jar instances.

    Matches real Monobank jar structure:
    - jar_id: alphanumeric string
    - balance/goal: integers in kopiykas
    - currencyCode: 980 (UAH) — jars are always in UAH
    """

    class Meta:
        model = Jar

    user_id = factory.LazyAttribute(lambda obj: obj.user.id if obj.user else None)
    user = factory.SubFactory(UserFactory)
    jar_id = factory.Sequence(lambda n: f"jarZuHWzqV{n:06d}")
    title = factory.Iterator(["На тепловізор", "На відпустку", "На авто", "На навчання", "Резервний фонд"])
    description = factory.LazyAttribute(lambda obj: obj.title)
    currency_code = 980  # Jars are always UAH
    balance = 1000000  # 10 000.00 UAH
    goal = 10000000  # 100 000.00 UAH

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs.pop("user", None)
        return super()._create(model_class, *args, **kwargs)


class TransactionFactory(BaseFactory):
    """Factory for creating Transaction instances.

    Matches real Monobank statement item structure:
    - transaction_id: short base64-like string (e.g., "ZuHWzqkKGVo=")
    - amount: negative for purchases, positive for income (in kopiykas)
    - mcc: Merchant Category Code (4-digit, e.g., 5411=grocery, 5812=restaurants)
    - balance: account balance after transaction
    """

    class Meta:
        model = Transaction

    account_id = factory.LazyAttribute(lambda obj: obj.account.id if obj.account else None)
    account = factory.SubFactory(AccountFactory)
    transaction_id = factory.Sequence(lambda n: f"ZuHWzqkKGVo{n:06d}")
    amount = -9500  # -95.00 UAH (purchase)
    currency_code = 980
    balance = 10050000  # 100 500.00 UAH after transaction
    description = factory.Iterator(
        [
            "Сільпо",
            "АТБ",
            "Глово",
            "Bolt",
            "Rozetka",
            "Нова Пошта",
            "Укрпошта",
            "Megogo",
            "Spotify",
        ]
    )
    mcc = factory.Iterator([5411, 5812, 5814, 4121, 5311, 4215, 4215, 4899, 4899])
    hold = False
    transaction_time = factory.LazyFunction(lambda: datetime.now(UTC))

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        kwargs.pop("account", None)
        return super()._create(model_class, *args, **kwargs)
