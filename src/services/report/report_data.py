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

import calendar
from calendar import monthrange
from datetime import UTC, date, datetime

from sqlalchemy import func

from src.database import db
from src.models.account import Account
from src.models.jar import Jar
from src.models.mcc import Mcc
from src.models.monthly_report import MonthlyReport
from src.models.transaction import Transaction
from src.models.user import User


from src.services.forecast_service import forecast_next_month
from src.services.report.report_theme import CATEGORY_COLORS

# Додані ML-сервіси:
from src.services.anomaly_service import detect_anomalies
from src.services.subscription_service import detect_subscriptions
MONTH_LABELS = {
    1: "Січ", 2: "Лют", 3: "Бер", 4: "Кві",
    5: "Тра", 6: "Чер", 7: "Лип", 8: "Сер",
    9: "Вер", 10: "Жов", 11: "Лис", 12: "Гру",
}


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

    def build(self, user_id: int, year: int, month: int) -> dict | None:
        """Main entry point: compute all report data for a user's month.

        Args:
            user_id: PK of the User.
            year: Report year (e.g. 2026).
            month: Report month (1–12).

        Returns:
            Dict with all keys the Jinja template expects. Full shape documented
            in docs/monthly-report-implementation-plan.md.
            Returns None if the user has no transactions in this month.
        """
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
        forecast_data = self._build_forecast(user_id, year, month, total_expenses)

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

        # ЗАПУСК ML МОДЕЛЕЙ ДЛЯ ПРОДАКШЕНУ
        anomalies_data = detect_anomalies(expense_txs)
        subscriptions_data = detect_subscriptions(expense_txs)

        subscriptions_total = sum(s["amount"] for s in subscriptions_data)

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
            "history_len": history_data.get("history_len", 0),
            **forecast_data,
            # Інтеграція нових реальних даних з ML-моделей:
            "anomalies": anomalies_data,
            "subscriptions": subscriptions_data,
            "subscriptions_total": subscriptions_total,
        }
    def _get_period(self, year: int, month: int) -> tuple[datetime, datetime]:
        """Return (start, end) datetimes for the given month."""
        start = datetime(year, month, 1, tzinfo=UTC)
        if month == 12:
            next_year = year + 1
            next_month = 1
        else:
            next_year = year
            next_month = month + 1
        end = datetime(next_year, next_month, 1, tzinfo=UTC)
        return start, end

    def _get_account_ids(self, user_id: int) -> list[int]:
        """Return list of account PKs for this user."""
        accounts = Account.query.with_entities(Account.id).filter_by(user_id=user_id).all()
        return [a[0] for a in accounts]

    def _get_transactions(
        self, account_ids: list[int], start: datetime, end: datetime
    ) -> list[tuple[Transaction, str, str]]:
        """Fetch transactions in the period, joined to their MCC category."""
        if not account_ids:
            return []

        category_expr = func.coalesce(Mcc.category, "Інше").label("category")
        description_expr = func.coalesce(Mcc.description, "Невідомо").label("description")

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
        return query.all()

    def _build_categories(self, expenses: list[tuple[Transaction, str, str]]) -> list[dict]:
        """Group expense transactions by their joined MCC category."""
        totals: dict[str, dict] = {}
        total_expenses = 0

        for tx, category, _ in expenses:
            amount = abs(tx.amount)
            total_expenses += amount

            if category not in totals:
                totals[category] = {"amount": 0, "count": 0}

            totals[category]["amount"] += amount
            totals[category]["count"] += 1

        sorted_categories = sorted(
            totals.items(), key=lambda item: item[1]["amount"], reverse=True
        )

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
        """Build per-day spending data for charts."""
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

        day_amounts = dict(daily_sums)

        return {
            "daily": daily_list,
            "moving_avg": moving_avg,
            "day_amounts": day_amounts,
        }

    def _build_top_transactions(
        self, expenses: list[tuple[Transaction, str, str]], limit: int = 20
    ) -> list[dict]:
        """Return the N largest expenses as dicts."""
        sorted_expenses = sorted(
            expenses, key=lambda item: abs(item[0].amount), reverse=True
        )
        top_expenses = sorted_expenses[:limit]

        result = []
        for tx, category, mcc_description in top_expenses:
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
        """Fetch jars for the user."""
        jars = Jar.query.filter_by(user_id=user_id).all()
        if not jars:
            return []

        result = []
        for jar in jars:
            title = getattr(jar, "title", None) or getattr(jar, "name", "Накопичення")

            result.append(
                {
                    "title": title,
                    "balance": getattr(jar, "balance", 0),
                    "goal": getattr(jar, "goal", None),
                    "delta": 0,
                }
            )

        return result

    def _build_comparison_baseline(self, user_id: int, year: int, month: int) -> dict:
        """Compute per-category averages from all prior MonthlyReport rows."""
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
        """Build cumulative expense curves for current vs previous month."""
        if days_in_month <= 0:
            return {"cum_current": [], "cum_prev": []}

        cum_current = []
        running_total = 0
        for i in range(days_in_month):
            if i < len(daily):
                running_total += daily[i].get("amount", 0)
            cum_current.append(running_total)

        cum_prev = []
        if prev_expenses > 0:
            for day in range(1, days_in_month + 1):
                cum_prev.append(round(prev_expenses * day / days_in_month))
        else:
            cum_prev = [0] * days_in_month

        return {
            "cum_current": cum_current,
            "cum_prev": cum_prev,
        }

    def _build_history(self, user_id: int, limit: int = 6) -> dict:
        """Load expense/savings history from prior MonthlyReport rows."""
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

        ordered_reports = list(reversed(reports))
        history = []
        savings_history = []

        for report in ordered_reports:
            label = MONTH_LABELS.get(report.month, str(report.month))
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

    def _build_forecast(
            self, user_id: int, year: int, month: int, current_expenses: int
    ) -> dict:
        """Forecast next-month spend using 'black' account transactions.

        Uses full historical data starting from Jan 2024 for the ML model training,
        but displays the standard 12 trailing months in the PDF report chart.
        """
        # 1. Знаходимо акаунти користувача з типом 'black'
        black_accounts = (
            Account.query.with_entities(Account.id)
            .filter_by(user_id=user_id, type="black")
            .all()
        )
        black_account_ids = [a[0] for a in black_accounts]

        # Підготовка сітки для 12 місяців звіту (для графіків та UI)
        report_slots: list[tuple[int, int]] = []
        curr_y, curr_m = year, month
        for _ in range(12):
            report_slots.append((curr_y, curr_m))
            curr_m -= 1
            if curr_m < 1:
                curr_m = 12
                curr_y -= 1
        report_slots.reverse()
        labels = [MONTH_LABELS.get(m, str(m)) for (_, m) in report_slots]

        if not black_account_ids:
            return {
                "forecast_months": labels,
                "forecast_actuals": [0] * len(labels),
                "forecast_amount": 0,
                "forecast_delta": 0,
            }

        # 2. Агрегуємо всю історію витрат помісячно починаючи з січня 2024 року для ML
        start_history_dt = datetime(2024, 1, 1, tzinfo=UTC)
        _, end_dt = self._get_period(year, month)

        monthly_txs = (
            db.session.query(
                func.extract("year", Transaction.transaction_time).label("tx_year"),
                func.extract("month", Transaction.transaction_time).label("tx_month"),
                func.sum(func.abs(Transaction.amount)).label("total_spent"),
            )
            .filter(
                Transaction.account_id.in_(black_account_ids),
                Transaction.amount < 0,
                Transaction.transaction_time >= start_history_dt,
                Transaction.transaction_time < end_dt,
            )
            .group_by("tx_year", "tx_month")
            .order_by("tx_year", "tx_month")
            .all()
        )

        spent_map = {
            (int(row.tx_year), int(row.tx_month)): int(row.total_spent)
            for row in monthly_txs
        }

        # Повна історія для навчання моделі (усі місяці з початку 2024 року до поточного)
        full_history_amounts = []
        # Генеруємо всі місяці від 2024-01 до (year, month)
        y_iter, m_iter = 2024, 1
        while (y_iter < year) or (y_iter == year and m_iter <= month):
            full_history_amounts.append(spent_map.get((y_iter, m_iter), 0))
            m_iter += 1
            if m_iter > 12:
                m_iter = 1
                y_iter += 1

        # 3. Викликаємо dynamic forecast ML service на основі ВСІЄЇ історії з 2024 року
        fc = forecast_next_month(full_history_amounts)
        forecast_amount = int(round(fc.point))

        # 4. Значення для відображення на графіку (строго останні 12 місяців)
        report_history_amounts = [spent_map.get(slot, 0) for slot in report_slots]

        # 5. Обчислюємо дельту порівняно з поточним місяцем
        baseline = current_expenses if current_expenses > 0 else (
            report_history_amounts[-1] if report_history_amounts else 0)
        if baseline > 0:
            forecast_delta = round((forecast_amount - baseline) / baseline * 100)
        else:
            forecast_delta = 0

        return {
            "forecast_months": labels,
            "forecast_actuals": report_history_amounts,
            "forecast_amount": forecast_amount,
            "forecast_delta": forecast_delta,
        }