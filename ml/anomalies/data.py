"""Transaction adapter shared by anomaly detectors."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from ml.subscriptions.data import Charge, load_charges


def monthly_totals(charges: list[Charge]) -> dict[date, dict[str, float]]:
    totals: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for charge in charges:
        totals[charge.occurred_on.replace(day=1)][charge.mcc] += charge.amount
    return {month: dict(categories) for month, categories in totals.items()}


__all__ = ["Charge", "load_charges", "monthly_totals"]
