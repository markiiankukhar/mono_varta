"""Report data aggregation service.

Queries the database for a user's transactions in a given month and computes
all the aggregated metrics that the PDF template needs.

MCC → category/description mapping is resolved with a SQL ``LEFT OUTER JOIN``
against the ``mcc_codes`` table (``Transaction.mcc == Mcc.code``). There is no
separate in-memory ``MccService``: the database performs the lookup, and any
transaction whose ``mcc`` is NULL or absent from ``mcc_codes`` falls back to
category ``"Інше"`` / description ``"Невідомо"`` via ``coalesce``.

────────────────────────────────────────────────────────────────────────────
How to test this class (shared setup)
────────────────────────────────────────────────────────────────────────────
All tests live in ``tests/services/test_report_data.py`` and use the Factory
Boy factories from ``tests/factories.py`` (``UserFactory``, ``AccountFactory``,
``TransactionFactory``, ``JarFactory``) plus the ``session`` fixture from
``tests/conftest.py`` (fresh in-memory DB per test).

Typical arrange step::

    user = UserFactory()
    account = AccountFactory(user_id=user.id)
    # July 2026 grocery purchase (amount is negative kopiykas)
    TransactionFactory(
        account_id=account.id,
        amount=-128_500,
        mcc=5411,  # → "Продукти" once mcc_codes is seeded
        transaction_time=datetime(2026, 7, 3, tzinfo=UTC),
    )

Category-join tests must seed the relevant ``Mcc`` rows (or insert them
directly) so the join resolves, e.g.::

    db.session.add(Mcc(code=5411, description="Продукти", category="Продукти"))

then assert ``ReportDataService().build(user.id, 2026, 7)`` returns the
expected shape. Cross-cutting edge cases every method should be exercised
against: an empty month (``build`` → ``None``), a transaction with ``mcc=None``
(→ "Інше"), and a user with no prior ``MonthlyReport`` rows (empty baseline /
history).
"""

from datetime import datetime
import calendar
from datetime import date
from calendar import monthrange
from src.models.user import User
from src.models.account import Account
from src.models.jar import Jar
from src.models.monthly_report import MonthlyReport
from src.models.transaction import Transaction
from datetime import UTC, datetime
from sqlalchemy import func
from src.database import db
from src.models.mcc import Mcc
from src.services.report.report_theme import CATEGORY_COLORS

class ReportDataService:
    """Aggregates transaction data for a single user + month into a dict for PDF rendering.

    Usage:
        service = ReportDataService()
        data = service.build(user_id=1, year=2026, month=7)
        # data is a dict ready to pass to ReportPdfService.generate()

    The MCC → category/description mapping is resolved in SQL via a LEFT OUTER
    JOIN to the ``mcc_codes`` table (see ``_get_transactions``); there is no
    in-memory MCC cache to load or manage.
    """

    def build(self, user_id: int, year: int, month: int) -> dict:
        """Main entry point: compute all report data for a user's month.

        Args:
            user_id: PK of the User.
            year: Report year (e.g. 2026).
            month: Report month (1–12).

        Returns:
            Dict with all keys the Jinja template expects. Full shape documented
            in docs/monthly-report-implementation-plan.md.
            Returns None if the user has no transactions in this month.

        Steps:
        1. Determine period: first day and last day of the month.
        2. Fetch all account IDs for user_id.
        3. Fetch transactions (joined to Mcc for category/description) in the period.
        4. If no transactions → return None (skip report).
        5. Separate income (amount > 0) and expenses (amount < 0).
        6. Call _build_categories() → category breakdown.
        7. Call _build_daily_series() → per-day data.
        8. Call _build_top_transactions() → top 20 expenses.
        9. Call _build_jars() → jar progress.
        10. Call _build_comparison_baseline() → avg6 data from prior MonthlyReports.
        11. Call _build_history() → last 6 months totals/savings.
        12. Compute derived KPIs (savings_rate, avg_daily, quiet_days, etc.).
        13. Assemble and return the full dict.

        Expected output:
            A dict (or None). Non-exhaustive shape::

                {
                    "user_name": "Олена Петренко",
                    "year": 2026, "month": 7, "month_name": "Липень 2026",
                    "total_expenses": 3_971_000,   # kopiykas
                    "total_income": 5_200_000,
                    "savings": 1_229_000,
                    "savings_rate": 23.6,          # percent
                    "avg_daily": 128_096,
                    "balance": 10_050_000,
                    "categories": [ {name, amount, count, share, avg, color}, ... ],
                    "daily": [ {day, amount, is_weekend}, ... ],
                    "moving_avg": [ ... ],
                    "top_transactions": [ {merchant, category, date, amount}, ... ],
                    "jars": [ {title, balance, goal, delta}, ... ],
                    "comparison": {avg_by_category, avg_total},
                    "history": [ {label, amount}, ... ],
                    "savings_history": [ {label, amount}, ... ],
                }

            Returns ``None`` when the user has no transactions in the period.

        How to test:
            Arrange a user + account + a handful of July 2026 transactions (and
            the matching ``Mcc`` rows), then call ``build(user.id, 2026, 7)`` and
            assert top-level totals (``total_expenses``, ``savings_rate``) and
            that ``len(categories)`` matches the distinct categories created.
            Edge case: with no transactions in the month, assert ``build`` returns
            ``None``.
        """
        #implement

        """Main entry point: compute all report data for a user's month."""
        start, end = self._get_period(year, month)

        account_ids = self._get_account_ids(user_id)
        if not account_ids:
            return None

        transactions = self._get_transactions(account_ids, start, end)
        if not transactions:
            return None

        income_txs = [tx for tx in transactions if tx[0].amount > 0]
        expense_txs = [tx for tx in transactions if tx[0].amount < 0]

        total_income = sum(tx[0].amount for tx in income_txs)
        total_expenses = sum(abs(tx[0].amount) for tx in expense_txs)
        savings = total_income - total_expenses

        categories = self._build_categories(expense_txs)
        daily_data = self._build_daily_series(expense_txs, year, month)
        top_transactions = self._build_top_transactions(expense_txs, limit=20)
        jars = self._build_jars(user_id)
        comparison = self._build_comparison_baseline(user_id, year, month)
        history_data = self._build_history(user_id, limit=6)

        days_in_month = monthrange(year, month)[1]

        savings_rate = round((savings / total_income * 100), 1) if total_income > 0 else 0.0
        avg_daily = round(total_expenses / days_in_month) if days_in_month > 0 else 0
        quiet_days = sum(1 for d in daily_data["daily"] if d["amount"] == 0)

        ukrainian_months = {
            1: "Січень", 2: "Лютий", 3: "Березень", 4: "Квітень",
            5: "Травень", 6: "Червень", 7: "Липень", 8: "Серпень",
            9: "Вересень", 10: "Жовтень", 11: "Листопад", 12: "Грудень"
        }
        month_name = f"{ukrainian_months.get(month, '')} {year}"

        user = User.query.get(user_id)
        user_name = user.full_name if user and hasattr(user, "full_name") else f"Користувач #{user_id}"
        prev_expenses = comparison.get("avg_total", 0)

        cumulative_data = self._build_cumulative(
            daily=daily_data["daily"],
            prev_expenses=prev_expenses,
            days_in_month=days_in_month
        )

        return {
            "user_name": user_name,
            "year": year,
            "month": month,
            "month_name": month_name,
            "total_expenses": total_expenses,
            "total_income": total_income,
            "savings": savings,
            "savings_rate": savings_rate,
            "avg_daily": avg_daily,
            "quiet_days": quiet_days,
            "categories": categories,
            "daily": daily_data["daily"],
            "moving_avg": daily_data["moving_avg"],
            "day_amounts": daily_data["day_amounts"],
            "cum_curr": cumulative_data["cum_current"],
            "cum_prev": cumulative_data["cum_prev"],
            "top_transactions": top_transactions,
            "jars": jars,
            "comparison": comparison,
            "history": history_data.get("history", []),
            "savings_history": history_data.get("savings_history", []),
            "history_len": history_data.get("history_len", 0),  # Додано важливий ключ
        }

    def _get_period(self, year: int, month: int) -> tuple[datetime, datetime]:
        """Return (start, end) datetimes for the given month.

        start = first day of month at 00:00:00 UTC
        end = first day of NEXT month at 00:00:00 UTC

        Expected output:
            For (2026, 7)::

                (datetime(2026, 7, 1, tzinfo=UTC), datetime(2026, 8, 1, tzinfo=UTC))

            December rolls over the year: (2026, 12) →
            ``(datetime(2026, 12, 1), datetime(2027, 1, 1))``.

        How to test:
            Pure function — no DB needed. Assert the tuple for a mid-year month
            and specifically for December to cover the year rollover. The range
            is half-open ``[start, end)`` so it must exclude the first instant of
            the next month.
        """
        # implement
        # 1. Створюємо дату початку: 1-ше число поточного року та місяця о 00:00:00 UTC
        start = datetime(year, month, 1, tzinfo=UTC)

        # 2. Розраховуємо наступний рік і місяць для кінцевої дати
        if month == 12:
            next_year = year + 1
            next_month = 1
        else:
            next_year = year
            next_month = month + 1

        # 3. Створюємо дату кінця: 1-ше число наступного місяця о 00:00:00 UTC
        end = datetime(next_year, next_month, 1, tzinfo=UTC)

        return start, end

    def _get_account_ids(self, user_id: int) -> list[int]:
        """Return list of account PKs for this user.

        Steps:
        1. Query Account.id where user_id = user_id.
        2. Return as flat list.

        Expected output:
            A flat list of ints, e.g. ``[1, 2]``. Empty list ``[]`` when the user
            has no accounts.

        How to test:
            Create a user with ``AccountFactory.create_batch(2, user_id=user.id)``
            and assert the returned list has length 2 and contains those IDs.
            Edge case: a user with no accounts → ``[]``.
        """
        # T implement
        accounts = Account.query.with_entities(Account.id).filter_by(user_id=user_id).all()
        return [a[0] for a in accounts]

    def _get_transactions(
        self, account_ids: list[int], start: datetime, end: datetime
    ) -> list[tuple[Transaction, str, str]]:
        """Fetch transactions in the period, joined to their MCC category.

        Uses a LEFT OUTER JOIN so transactions with a NULL or unknown ``mcc``
        are still returned (they simply fall back to the "Інше"/"Невідомо"
        defaults). This replaces the former in-memory MccService lookup.

        Steps:
        1. Build a query selecting Transaction plus the joined category and
           description:
               category = func.coalesce(Mcc.category, "Інше")
               description = func.coalesce(Mcc.description, "Невідомо")
        2. LEFT OUTER JOIN Mcc ON Transaction.mcc == Mcc.code.
        3. Filter Transaction.account_id IN account_ids
           AND Transaction.transaction_time >= start
           AND Transaction.transaction_time < end.
        4. Order by transaction_time ASC.
        5. Return list of (transaction, category, description) rows.

        Expected output:
            A list of 3-tuples ordered by time, e.g.::

                [
                    (<Transaction 12: -128500>, "Продукти", "Продукти"),
                    (<Transaction 13: -45000>, "Інше", "Невідомо"),  # mcc was NULL
                ]

            Empty list ``[]`` when no transactions fall in the period.

        How to test:
            Seed ``Mcc(code=5411, category="Продукти", description="Продукти")``,
            create one transaction with ``mcc=5411`` and one with ``mcc=None`` in
            July 2026, then assert:
              - both rows are returned (LEFT JOIN keeps the NULL-mcc row),
              - the 5411 row resolves to "Продукти",
              - the NULL-mcc row resolves to ("Інше", "Невідомо"),
              - a transaction dated August 2026 is excluded (half-open range).
        """
        #  implement
        if not account_ids:
            return []

        # 1. Формуємо вирази для категорії та опису з дефолтними значеннями
        category_expr = func.coalesce(Mcc.category, "Інше").label("category")
        description_expr = func.coalesce(Mcc.description, "Невідомо").label("description")

        # 2. Будуємо SQL-запит з LEFT OUTER JOIN
        query = (
            db.session.query(Transaction, category_expr, description_expr)
            .outerjoin(Mcc, Transaction.mcc == Mcc.code)
            .filter(
                Transaction.account_id.in_(account_ids),
                Transaction.transaction_time >= start,
                Transaction.transaction_time < end,
            )
            .order_by(Transaction.transaction_time.asc())
        )

        # 3. Повертаємо список кортежів: [(Transaction, "Категорія", "Опис"), ...]
        return query.all()

    def _build_categories(self, expenses: list[tuple[Transaction, str, str]]) -> list[dict]:
        """Group expense transactions by their joined MCC category.

        Args:
            expenses: List of (transaction, category, description) tuples with
                amount < 0, as returned by _get_transactions().

        Returns:
            List of dicts sorted by amount descending:
            [{"name": "Продукти", "amount": 1285000, "count": 42,
              "share": 26.5, "avg": 30595, "color": "#2F6F6A"}, ...]

        Steps:
        1. For each (tx, category, _description) row, accumulate per category:
           total abs(amount) and count. The category already comes from the SQL
           join, so no per-row lookup is needed.
        2. Sort by amount descending.
        3. Compute share (% of total expenses) and avg (amount / count).
        4. Assign color from report_theme.CATEGORY_COLORS by position.
        5. Return the list.

        Expected output:
            Sorted list, largest category first::

                [
                    {"name": "Продукти", "amount": 1_285_000, "count": 42,
                     "share": 26.5, "avg": 30_595, "color": "#2F6F6A"},
                    {"name": "Інше", "amount": 45_000, "count": 1,
                     "share": 0.9, "avg": 45_000, "color": "#4E9E97"},
                ]

        How to test:
            Feed a hand-built list of (Transaction, category, description) tuples
            (transactions can be ``TransactionFactory.build()`` — no DB commit
            needed) covering two categories, then assert ordering by amount desc,
            that ``share`` sums to ~100, ``avg == amount // count``, and colors
            are assigned by position. Edge case: a tuple with category "Інше"
            (from a NULL mcc) still aggregates correctly.
        """
        # implement
        # 1. Агрегуємо суму та кількість за кожною категорією
        totals: dict[str, dict] = {}
        total_expenses = 0

        for tx, category, _ in expenses:
            amount = abs(tx.amount)
            total_expenses += amount

            if category not in totals:
                totals[category] = {"amount": 0, "count": 0}

            totals[category]["amount"] += amount
            totals[category]["count"] += 1

        # 2. Сортуємо категорії за сумою витрат (від найбільшої)
        sorted_categories = sorted(
            totals.items(), key=lambda item: item[1]["amount"], reverse=True
        )

        # 3. Формуємо підсумковий список із розрахованими share, avg та кольором
        result = []
        for index, (cat_name, data) in enumerate(sorted_categories):
            cat_amount = data["amount"]
            cat_count = data["count"]

            share = (
                round((cat_amount / total_expenses) * 100, 1)
                if total_expenses > 0
                else 0.0
            )
            avg = cat_amount // cat_count if cat_count > 0 else 0
            color = CATEGORY_COLORS[index % len(CATEGORY_COLORS)]

            result.append(
                {
                    "name": cat_name,
                    "amount": cat_amount,
                    "count": cat_count,
                    "share": share,
                    "avg": avg,
                    "color": color,
                }
            )

        return result

    def _build_daily_series(
        self, expenses: list[tuple[Transaction, str, str]], year: int, month: int
    ) -> dict:
        """Build per-day spending data for charts.

        Args:
            expenses: (transaction, category, description) tuples with amount < 0.

        Returns:
            Dict with keys:
            - "daily": [{day, amount, is_weekend}, ...]
            - "moving_avg": [7-day rolling avg, ...]
            - "day_amounts": {day_num: amount} for calendar heatmap

        Steps:
        1. Initialize all days of month with amount = 0.
        2. Sum abs(amount) of expenses per day (use tx.transaction_time.day).
        3. Mark weekends (weekday() >= 5).
        4. Compute 7-day rolling average.
        5. Return as dict.

        Expected output:
            For July 2026 (31 days)::

                {
                    "daily": [
                        {"day": 1, "amount": 0, "is_weekend": False},
                        {"day": 3, "amount": 128_500, "is_weekend": False},
                        ...
                    ],  # length 31
                    "moving_avg": [ ... ],   # length 31
                    "day_amounts": {3: 128_500, ...},
                }

        How to test:
            Create expenses on a weekday (e.g. 2026-07-03, a Friday) and a weekend
            day (2026-07-05, a Sunday), then assert:
              - ``daily`` has one entry per calendar day (31 for July),
              - days with no spending have ``amount == 0``,
              - the Sunday entry has ``is_weekend is True``,
              - ``moving_avg`` has the same length as ``daily``.
        """
        # : implement
        # 1. Визначаємо кількість днів у місяці (наприклад, 31 для липня)
        _, num_days = calendar.monthrange(year, month)

        daily_sums = {day: 0 for day in range(1, num_days + 1)}

        for tx, _, _ in expenses:
            day = tx.transaction_time.day
            if day in daily_sums:
                daily_sums[day] += abs(tx.amount)

        daily_list = []
        for day in range(1, num_days + 1):
            dt = date(year, month, day)
            is_weekend = dt.weekday() >= 5

            daily_list.append(
                {
                    "day": day,
                    "amount": daily_sums[day],
                    "is_weekend": is_weekend,
                }
            )

        moving_avg = []
        for i in range(num_days):
            window_start = max(0, i - 6)
            window = [daily_list[j]["amount"] for j in range(window_start, i + 1)]
            avg = round(sum(window) / len(window))
            moving_avg.append(avg)

        # ПОПРАВКА: day_amounts має містити всі дні місяця без фільтрації `if amount > 0`
        day_amounts = dict(daily_sums)

        return {
            "daily": daily_list,
            "moving_avg": moving_avg,
            "day_amounts": day_amounts,
        }

    def _build_top_transactions(
        self, expenses: list[tuple[Transaction, str, str]], limit: int = 20
    ) -> list[dict]:
        """Return the N largest expenses as dicts.

        Args:
            expenses: (transaction, category, description) tuples with amount < 0.

        Returns:
            [{"merchant": "Zara", "category": "Одяг", "date": "12.07", "amount": 418000}, ...]

        Steps:
        1. Sort tuples by abs(transaction.amount) descending.
        2. Take first `limit` items.
        3. Map each to a dict using the transaction's merchant_name/description,
           the joined category, the formatted date (DD.MM), and abs(amount).
           The category comes straight from the SQL join tuple — no MCC lookup.

        Expected output:
            Up to ``limit`` dicts, largest first::

                [
                    {"merchant": "Zara", "category": "Одяг та взуття",
                     "date": "12.07", "amount": 418_000},
                    ...
                ]

            Empty list when there are no expenses.

        How to test:
            Build 25 (Transaction, category, description) tuples with varied
            amounts, call with ``limit=20`` and assert exactly 20 are returned,
            sorted by ``amount`` descending, and that ``category`` matches the
            tuple's joined value (including "Інше" for a NULL-mcc transaction).
            Verify the date is formatted "DD.MM".
        """
        # : implement
        sorted_expenses = sorted(
            expenses, key=lambda item: abs(item[0].amount), reverse=True
        )
        top_expenses = sorted_expenses[:limit]

        result = []
        for tx, category, mcc_description in top_expenses:
            # Спочатку шукаємо merchant_name / description у Transaction,
            # якщо немає — fallback на mcc_description з JOIN
            merchant = (
                    getattr(tx, "merchant_name", None)
                    or getattr(tx, "description", None)
                    or mcc_description
                    or "Невідомо"
            )
            formatted_date = tx.transaction_time.strftime("%d.%m")

            result.append(
                {
                    "merchant": merchant,
                    "category": category,
                    "date": formatted_date,
                    "amount": abs(tx.amount),
                }
            )

        return result
    def _build_jars(self, user_id: int) -> list[dict]:
        """Fetch jars for the user.

        Returns:
            [{"title": "Відпустка", "balance": 4500000, "goal": 8000000, "delta": ...}, ...]

        Steps:
        1. Query Jar where user_id = user_id.
        2. For each jar, compute delta (change this month) from jar transactions or
           just use current balance (delta requires comparing with prior month's report).
        3. Return list of dicts.

        Expected output:
            One dict per jar::

                [
                    {"title": "На відпустку", "balance": 4_500_000,
                     "goal": 8_000_000, "delta": 0},
                ]

            Empty list when the user has no jars.

        How to test:
            Create jars with ``JarFactory.create_batch(2, user_id=user.id)`` and
            assert the returned list length is 2 and each dict carries ``title``,
            ``balance`` and ``goal`` matching the factory values. Edge case: a
            user with no jars → ``[]``.
        """
        # : implement
        # 1. Шукаємо всі "банки" користувача
        jars = Jar.query.filter_by(user_id=user_id).all()
        if not jars:
            return []

        result = []
        for jar in jars:
            # Зчитуємо title (або name як fallback, залежно від атрибута в модельці Jar)
            title = getattr(jar, "title", None) or getattr(jar, "name", "Накопичення")

            result.append(
                {
                    "title": title,
                    "balance": getattr(jar, "balance", 0),
                    "goal": getattr(jar, "goal", None),
                    "delta": 0,  # За дефолтом 0, як вказано в docstring
                }
            )

        return result

    def _build_comparison_baseline(self, user_id: int, year: int, month: int) -> dict:
        """Compute per-category averages from all prior MonthlyReport rows.

        Args:
            user_id: User PK.
            year, month: Current report month (excluded from average).

        Returns:
            Dict with:
            - "avg_by_category": {"Продукти": 1195000, ...}
            - "avg_total": 3971000
            Empty if no prior reports exist.

        Steps:
        1. Query MonthlyReport for user_id where (year, month) < current.
        2. If no rows → return empty.
        3. Extract "categories" from each row's aggregations JSONB.
        4. Average each category's amount across all months.
        5. Return the averages.

        Expected output:
            With two prior reports::

                {
                    "avg_by_category": {"Продукти": 1_195_000, "Транспорт": 640_000},
                    "avg_total": 1_835_000,
                }

            With no prior reports → ``{}`` (empty dict).

        How to test:
            Insert two ``MonthlyReport`` rows for months before the target with
            known ``aggregations["categories"]`` amounts, then assert
            ``avg_by_category`` equals the arithmetic mean per category and
            ``avg_total`` is their sum. Edge case: no prior reports → returns an
            empty dict (drives the "first report skips comparison page" behavior).
        """
        #
        """Compute per-category averages from all prior MonthlyReport rows."""
        # Виправлено розстановку дужок для бітових операторів SQLAlchemy
        prior_reports = (
            MonthlyReport.query.filter(
                MonthlyReport.user_id == user_id,
                (MonthlyReport.year < year)
                | ((MonthlyReport.year == year) & (MonthlyReport.month < month)),
            )
            .order_by(MonthlyReport.year.desc(), MonthlyReport.month.desc())
            .all()
        )

        if not prior_reports:
            return {}

        num_reports = len(prior_reports)
        category_totals: dict[str, int] = {}

        for report in prior_reports:
            aggregations = report.aggregations or {}
            categories = aggregations.get("categories", [])

            for cat in categories:
                name = cat.get("name")
                amount = cat.get("amount", 0)
                if name:
                    category_totals[name] = category_totals.get(name, 0) + amount

        avg_by_category = {
            cat_name: round(total_amount / num_reports)
            for cat_name, total_amount in category_totals.items()
        }

        avg_total = sum(avg_by_category.values())

        return {
            "avg_by_category": avg_by_category,
            "avg_total": avg_total,
        }
    def _build_cumulative(
        self, daily: list[dict], prev_expenses: int, days_in_month: int
    ) -> dict:
        """Build cumulative expense curves for current vs previous month.

        Returns:
            {"cum_current": [running sums...], "cum_prev": [running sums...]}

        Steps:
        1. Compute running sum of daily amounts for current month.
        2. For previous month, distribute prev_expenses evenly across days
           (or load from prior MonthlyReport if available).
        3. Return both as lists of length days_in_month.

        Expected output:
            For ``days_in_month=3``, daily amounts [100, 0, 50], prev_expenses=300::

                {
                    "cum_current": [100, 100, 150],
                    "cum_prev": [100, 200, 300],   # 300 spread evenly
                }

        How to test:
            Pure function — pass a small hand-built ``daily`` list, a
            ``prev_expenses`` total and ``days_in_month`` and assert both lists
            have length ``days_in_month``, ``cum_current`` is monotonic
            non-decreasing, and ``cum_prev[-1] == prev_expenses``.
        """
        # : implement
        if days_in_month <= 0:
            return {"cum_current": [], "cum_prev": []}

            # 1. Накопичувальна сума для поточного місяця (гарантуємо довжину days_in_month)
        cum_current = []
        running_total = 0
        for i in range(days_in_month):
            if i < len(daily):
                running_total += daily[i].get("amount", 0)
            cum_current.append(running_total)

        # 2. Рівномірне розбиття витрат минулого місяця (cum_prev)
        cum_prev = []
        if prev_expenses > 0:
            for day in range(1, days_in_month + 1):
                # Формула round(prev_expenses * day / days_in_month)
                # гарантує монотонність та exact cum_prev[-1] == prev_expenses
                cum_prev.append(round(prev_expenses * day / days_in_month))
        else:
            cum_prev = [0] * days_in_month

        return {
            "cum_current": cum_current,
            "cum_prev": cum_prev,
        }

    def _build_history(self, user_id: int, limit: int = 6) -> dict:
        """Load expense/savings history from prior MonthlyReport rows.

        Returns:
            {
                "history": [{"label": "Лют", "amount": 3820000}, ...],
                "savings_history": [{"label": "Лют", "amount": 980000}, ...],
                "history_len": 6
            }

        Steps:
        1. Query last `limit` MonthlyReport rows for user, ordered by year/month.
        2. Extract total_expenses and savings from aggregations.
        3. Format month labels in Ukrainian (abbreviated).

        Expected output:
            With three prior reports (Feb–Apr)::

                {
                    "history": [
                        {"label": "Лют", "amount": 3_820_000},
                        {"label": "Бер", "amount": 4_010_000},
                        {"label": "Кві", "amount": 3_650_000},
                    ],
                    "savings_history": [
                        {"label": "Лют", "amount": 980_000}, ...
                    ],
                    "history_len": 3,
                }

            With no prior reports → empty ``history``/``savings_history`` and
            ``history_len == 0``.

        How to test:
            Insert several ``MonthlyReport`` rows with ``aggregations`` holding
            ``total_expenses`` and ``savings``, call with ``limit=6`` and assert
            at most 6 entries are returned ordered chronologically, the Ukrainian
            month label is abbreviated (e.g. "Лют"), and ``history_len`` matches
            the number of rows. Edge case: no prior reports → empty lists.
        """

        """Load expense/savings history from prior MonthlyReport rows."""
        month_labels = {
            1: "Січ", 2: "Лют", 3: "Бер", 4: "Кві",
            5: "Тра", 6: "Чер", 7: "Лип", 8: "Сер",
            9: "Вер", 10: "Жов", 11: "Лис", 12: "Гру",
        }

        reports = (
            MonthlyReport.query.filter(MonthlyReport.user_id == user_id)
            .order_by(MonthlyReport.year.desc(), MonthlyReport.month.desc())
            .limit(limit)
            .all()
        )

        if not reports:
            return {
                "history": [],
                "savings_history": [],
                "history_len": 0,
            }

        # Розвертаємо список для хронологічного порядку (від давнішого до новішого)
        ordered_reports = list(reversed(reports))

        history = []
        savings_history = []

        for report in ordered_reports:
            label = month_labels.get(report.month, str(report.month))
            aggregations = report.aggregations or {}

            total_expenses = aggregations.get("total_expenses", 0)
            savings = aggregations.get("savings", 0)

            history.append({"label": label, "amount": total_expenses})
            savings_history.append({"label": label, "amount": savings})

        return {
            "history": history,
            "savings_history": savings_history,
            "history_len": len(history),
        }