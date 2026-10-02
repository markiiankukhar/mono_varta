"""Heuristic, statistical, and DBSCAN recurring-charge detectors."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median, pstdev
from typing import Iterable

import numpy as np

from ml.subscriptions.data import Charge


CADENCES = {"weekly": (7, 2), "biweekly": (14, 3), "monthly": (30, 4), "annual": (365, 35)}


@dataclass(frozen=True)
class RecurringPrediction:
    algorithm: str
    key: str
    cadence: str
    confidence: float
    last_date: date
    next_date: date
    predicted_amount: float
    occurrences: int


def grouped(charges: Iterable[Charge]) -> dict[str, list[Charge]]:
    result: dict[str, list[Charge]] = defaultdict(list)
    for charge in charges:
        result[charge.key].append(charge)
    return {key: sorted(items, key=lambda item: item.occurred_on) for key, items in result.items()}


def intervals(items: list[Charge]) -> list[int]:
    return [(right.occurred_on - left.occurred_on).days for left, right in zip(items, items[1:])]


def classify_cadence(gaps: list[int]) -> tuple[str, float] | None:
    """Return closest supported cadence and its relative regularity confidence."""
    if not gaps:
        return None
    typical = float(np.median(gaps))
    choice = min(CADENCES, key=lambda cadence: abs(typical - CADENCES[cadence][0]))
    expected, tolerance = CADENCES[choice]
    if abs(typical - expected) > tolerance:
        return None
    cv = float(np.std(gaps) / typical) if typical else 1.0
    return choice, max(0.0, min(1.0, 1.0 - cv))


def heuristic_predictions(charges: list[Charge]) -> list[RecurringPrediction]:
    """6A: three monthly occurrences with tightly grouped 28--31 day gaps."""
    predictions: list[RecurringPrediction] = []
    for key, items in grouped(charges).items():
        gaps = intervals(items)
        if len(items) < 3 or not gaps:
            continue
        median_gap = median(gaps)
        spread = pstdev(gaps) if len(gaps) > 1 else 0.0
        if not 28 <= median_gap <= 31 or spread > 3:
            continue
        predictions.append(RecurringPrediction(
            "6A_rule_heuristic", key, "monthly", max(0.0, 1.0 - spread / 4), items[-1].occurred_on,
            items[-1].occurred_on + timedelta(days=round(median_gap)), median([item.amount for item in items]), len(items),
        ))
    return predictions


def interval_stat_predictions(charges: list[Charge]) -> list[RecurringPrediction]:
    """6B: NumPy interval statistics, cadence classification, and CV confidence."""
    predictions: list[RecurringPrediction] = []
    for key, items in grouped(charges).items():
        gaps = intervals(items)
        if len(items) < 3 or not (classification := classify_cadence(gaps)):
            continue
        cadence, confidence = classification
        predictions.append(RecurringPrediction(
            "6B_interval_statistics", key, cadence, confidence, items[-1].occurred_on,
            items[-1].occurred_on + timedelta(days=round(float(np.median(gaps)))),
            float(np.median([item.amount for item in items])), len(items),
        ))
    return predictions


def dbscan_predictions(charges: list[Charge]) -> list[RecurringPrediction]:
    """6D: DBSCAN finds regular clusters despite amount/day-of-month variation.

    Clustering is performed per normalised merchant key.  Its features are
    relative amount, day of month, and preceding interval; grouping by key
    prevents unrelated merchants from clustering merely because they charge
    on the same day.
    """
    try:
        from sklearn.cluster import DBSCAN
    except ImportError as error:
        raise RuntimeError("scikit-learn is required for DBSCAN subscription detection.") from error

    predictions: list[RecurringPrediction] = []
    for key, items in grouped(charges).items():
        if len(items) < 3:
            continue
        gaps = intervals(items)
        # Associate every charge after the first with its preceding interval.
        amount_center = float(np.median([item.amount for item in items])) or 1.0
        features = np.array([
            [item.amount / amount_center, item.occurred_on.day / 31, gap / 30]
            for item, gap in zip(items[1:], gaps)
        ])
        labels = DBSCAN(eps=0.30, min_samples=2).fit_predict(features)
        active_labels = [label for label in set(labels) if label >= 0]
        if not active_labels:
            continue
        label = max(active_labels, key=lambda current: int(np.sum(labels == current)))
        clustered = [items[index + 1] for index, current in enumerate(labels) if current == label]
        cluster_gaps = [gap for gap, current in zip(gaps, labels) if current == label]
        if len(clustered) < 2 or not (classification := classify_cadence(cluster_gaps)):
            continue
        cadence, confidence = classification
        # An active subscription needs its latest charge in the regular cluster.
        if clustered[-1].occurred_on != items[-1].occurred_on:
            continue
        predictions.append(RecurringPrediction(
            "6D_dbscan", key, cadence, confidence, items[-1].occurred_on,
            items[-1].occurred_on + timedelta(days=round(float(np.median(cluster_gaps)))),
            float(np.median([item.amount for item in clustered])), len(clustered) + 1,
        ))
    return predictions
