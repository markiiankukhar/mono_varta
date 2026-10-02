"""Baseline formulas and scikit-learn spending regression models."""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from datetime import date
from typing import Protocol

from ml.forecasting.data import Expense, daily_category_totals, monthly_category_totals


def _categories(history: list[Expense]) -> list[str]:
    return sorted({expense.category for expense in history})


def _month_delta(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month


class ForecastModel(Protocol):
    name: str

    def predict(self, history: list[Expense], target_month: date) -> dict[str, float]: ...


class HistoricalAverage:
    """Mean monthly category spending, treating an absent category as zero."""

    name = "historical_average"

    def predict(self, history: list[Expense], target_month: date) -> dict[str, float]:
        totals = monthly_category_totals(history)
        months = sorted(totals)
        return {
            category: sum(totals[month].get(category, 0.0) for month in months) / len(months)
            for category in _categories(history)
        }


class WeekdayWeighted:
    """Forecast each category from trailing-three-month weekday daily averages."""

    name = "weekday_weighted_3m"

    def predict(self, history: list[Expense], target_month: date) -> dict[str, float]:
        history_months = sorted(monthly_category_totals(history))[-3:]
        first_month = history_months[0]
        daily = daily_category_totals(
            [expense for expense in history if expense.occurred_on >= first_month]
        )
        observed_days: dict[int, int] = defaultdict(int)
        sums: dict[str, dict[int, float]] = defaultdict(lambda: defaultdict(float))
        cursor = first_month
        last = max(daily)
        while cursor <= last:
            observed_days[cursor.weekday()] += 1
            for category, amount in daily.get(cursor, {}).items():
                sums[category][cursor.weekday()] += amount
            cursor = date.fromordinal(cursor.toordinal() + 1)

        target_days = calendar.monthrange(target_month.year, target_month.month)[1]
        prediction: dict[str, float] = {}
        for category in _categories(history):
            total = 0.0
            for day_number in range(1, target_days + 1):
                weekday = date(target_month.year, target_month.month, day_number).weekday()
                total += sums[category][weekday] / max(observed_days[weekday], 1)
            prediction[category] = total
        return prediction


class SklearnRegressor:
    """Category-month regression with lag, rolling-total, and calendar features."""

    def __init__(self, kind: str) -> None:
        if kind not in {"ridge", "gradient_boosting"}:
            raise ValueError(f"Unsupported model: {kind}")
        self.kind = kind
        self.name = kind

    @staticmethod
    def _features(category: str, month: date, category_values: list[float]) -> dict[str, object]:
        days = calendar.monthrange(month.year, month.month)[1]
        weekday_counts = [
            sum(date(month.year, month.month, day).weekday() == weekday for day in range(1, days + 1))
            for weekday in range(7)
        ]
        features: dict[str, object] = {
            "category": category,
            "month_sin": math.sin(2 * math.pi * month.month / 12),
            "month_cos": math.cos(2 * math.pi * month.month / 12),
            "days_in_month": days,
            "lag_1": category_values[-1] if category_values else 0.0,
            "lag_2": category_values[-2] if len(category_values) >= 2 else 0.0,
            "rolling_3": sum(category_values[-3:]) / min(len(category_values), 3) if category_values else 0.0,
        }
        features.update({f"weekday_{weekday}": count for weekday, count in enumerate(weekday_counts)})
        return features

    def predict(self, history: list[Expense], target_month: date) -> dict[str, float]:
        try:
            from sklearn.ensemble import GradientBoostingRegressor
            from sklearn.feature_extraction import DictVectorizer
            from sklearn.linear_model import Ridge
        except ImportError as error:
            raise RuntimeError(
                "scikit-learn is required for sklearn models. Install project ML dependencies first."
            ) from error

        totals = monthly_category_totals(history)
        months = sorted(totals)
        categories = _categories(history)
        rows: list[dict[str, object]] = []
        targets: list[float] = []
        # A row predicting month i may only observe category values before i.
        for index in range(2, len(months)):
            month = months[index]
            for category in categories:
                past = [totals[previous].get(category, 0.0) for previous in months[:index]]
                rows.append(self._features(category, month, past))
                targets.append(totals[month].get(category, 0.0))
        if not rows:
            # Regression needs two lagged observations; degrade gracefully on short history.
            return HistoricalAverage().predict(history, target_month)

        vectorizer = DictVectorizer(sparse=True)
        training_features = vectorizer.fit_transform(rows)
        estimator = Ridge(alpha=10.0) if self.kind == "ridge" else GradientBoostingRegressor(
            n_estimators=100, max_depth=2, learning_rate=0.05, random_state=42
        )
        # GradientBoostingRegressor does not accept a sparse design matrix.
        if self.kind == "gradient_boosting":
            training_features = training_features.toarray()
        estimator.fit(training_features, targets)
        forecast_rows = []
        for category in categories:
            past = [totals[month].get(category, 0.0) for month in months]
            forecast_rows.append(self._features(category, target_month, past))
        forecast_features = vectorizer.transform(forecast_rows)
        if self.kind == "gradient_boosting":
            forecast_features = forecast_features.toarray()
        values = estimator.predict(forecast_features)
        return {category: max(0.0, float(value)) for category, value in zip(categories, values, strict=True)}
