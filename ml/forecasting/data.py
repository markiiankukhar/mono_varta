"""CSV loading and monthly spending aggregation.

Amounts in the public export are stored in minor currency units.  This module
converts them to the currency's major unit (UAH for the supplied export).
"""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass(frozen=True)
class Expense:
    """One outgoing transaction used by the forecasting models."""

    occurred_on: date
    amount: float
    category: str


def load_expenses(csv_path: str | Path) -> list[Expense]:
    """Read negative transactions from a Monobank public-export CSV.

    ``mcc`` is used as the stable category identifier because public exports
    do not include the application's MCC-to-category lookup table.  Missing
    MCCs are grouped under ``unknown``.
    """
    expenses: list[Expense] = []
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            try:
                amount_minor = int(row["amount"])
                occurred_on = datetime.fromisoformat(row["transaction_time"]).date()
            except (KeyError, TypeError, ValueError):
                continue
            if amount_minor >= 0:
                continue
            category = (row.get("mcc") or "unknown").strip() or "unknown"
            expenses.append(Expense(occurred_on, -amount_minor / 100, category))
    if not expenses:
        raise ValueError("No outgoing transactions were found in the CSV.")
    return expenses


def month_start(value: date) -> date:
    return value.replace(day=1)


def available_months(expenses: list[Expense]) -> list[date]:
    """Return transaction months in chronological order."""
    return sorted({month_start(expense.occurred_on) for expense in expenses})


def monthly_category_totals(expenses: list[Expense]) -> dict[date, dict[str, float]]:
    """Aggregate expenses into ``month -> MCC category -> amount``."""
    result: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for expense in expenses:
        result[month_start(expense.occurred_on)][expense.category] += expense.amount
    return {month: dict(categories) for month, categories in result.items()}


def daily_category_totals(expenses: list[Expense]) -> dict[date, dict[str, float]]:
    result: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for expense in expenses:
        result[expense.occurred_on][expense.category] += expense.amount
    return {day: dict(categories) for day, categories in result.items()}
