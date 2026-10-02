"""Rule-based, robust-statistical, and IsolationForest anomaly detectors."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import numpy as np

from ml.anomalies.data import Charge, monthly_totals


@dataclass(frozen=True)
class Anomaly:
    algorithm: str
    scope: str  # ``category`` or ``transaction``
    category: str
    merchant: str
    occurred_on: date
    amount: float
    score: float
    reason: str

    @property
    def identity(self) -> tuple[str, str, date, float]:
        """Stable matching key for holdout evaluation."""
        return self.scope, self.category, self.occurred_on, round(self.amount, 2)


def _category_series(history: list[Charge], category: str) -> list[float]:
    totals = monthly_totals(history)
    months = sorted(totals)
    return [totals[month].get(category, 0.0) for month in months]


def ratio_threshold(history: list[Charge], current: list[Charge], ratio: float = 1.5, percentile: float = 95) -> list[Anomaly]:
    """7A: category ratio spikes and high-percentile individual transactions."""
    result: list[Anomaly] = []
    current_totals = monthly_totals(current)
    target = next(iter(current_totals), None)
    if target is None:
        return result
    for category, amount in current_totals[target].items():
        prior = _category_series(history, category)
        average = float(np.mean(prior)) if prior else 0.0
        if average > 0 and amount / average > ratio:
            result.append(Anomaly("7A_ratio_threshold", "category", category, "", target, amount, amount / average, f"{amount / average:.2f}x prior monthly average"))
    by_category: dict[str, list[float]] = defaultdict(list)
    for charge in history:
        by_category[charge.mcc].append(charge.amount)
    for charge in current:
        values = by_category[charge.mcc]
        if len(values) >= 4:
            cutoff = float(np.percentile(values, percentile))
            if charge.amount > cutoff:
                result.append(Anomaly("7A_ratio_threshold", "transaction", charge.mcc, charge.merchant, charge.occurred_on, charge.amount, charge.amount / max(cutoff, 0.01), f"above category P{percentile:.0f} ({cutoff:.2f} UAH)"))
    return result


def robust_zscore(history: list[Charge], current: list[Charge], threshold: float = 2.0) -> list[Anomaly]:
    """7B: monthly category spikes measured with median absolute deviation."""
    result: list[Anomaly] = []
    current_totals = monthly_totals(current)
    target = next(iter(current_totals), None)
    if target is None:
        return result
    for category, amount in current_totals[target].items():
        values = np.array(_category_series(history, category), dtype=float)
        if len(values) < 3:
            continue
        center = float(np.median(values))
        mad = float(np.median(np.abs(values - center)))
        score = (0.6745 * (amount - center) / mad) if mad else (float("inf") if amount != center else 0.0)
        if abs(score) > threshold:
            severity = min(10.0, abs(score)) if np.isfinite(score) else 10.0
            result.append(Anomaly("7B_robust_zscore", "category", category, "", target, amount, severity, f"robust z={score:.2f}; median={center:.2f}, MAD={mad:.2f}"))
    return result


def iqr_outliers(history: list[Charge], current: list[Charge], multiplier: float = 1.5) -> list[Anomaly]:
    """7C: individual expense values above each category's IQR upper fence."""
    by_category: dict[str, list[float]] = defaultdict(list)
    for charge in history:
        by_category[charge.mcc].append(charge.amount)
    result: list[Anomaly] = []
    for charge in current:
        values = by_category[charge.mcc]
        if len(values) < 4:
            continue
        q1, q3 = np.percentile(values, [25, 75])
        iqr = q3 - q1
        fence = float(q3 + multiplier * iqr)
        if charge.amount > fence:
            score = (charge.amount - fence) / max(iqr, 1.0)
            result.append(Anomaly("7C_iqr_outlier", "transaction", charge.mcc, charge.merchant, charge.occurred_on, charge.amount, score, f"above IQR fence {fence:.2f} UAH"))
    return result


def isolation_forest(history: list[Charge], current: list[Charge], contamination: float = 0.08) -> list[Anomaly]:
    """7D: multivariate transaction outliers using amount, MCC, and calendar data."""
    try:
        from sklearn.ensemble import IsolationForest
    except ImportError as error:
        raise RuntimeError("scikit-learn is required for IsolationForest detection.") from error
    if len(history) < 12 or not current:
        return []
    categories = {category: index for index, category in enumerate(sorted({item.mcc for item in history}))}
    def features(item: Charge) -> list[float]:
        return [np.log1p(item.amount), categories.get(item.mcc, -1), item.occurred_on.weekday(), item.occurred_on.day]
    model = IsolationForest(contamination=contamination, random_state=42)
    model.fit(np.array([features(item) for item in history]))
    matrix = np.array([features(item) for item in current])
    labels = model.predict(matrix)
    scores = -model.score_samples(matrix)
    return [
        Anomaly("7D_isolation_forest", "transaction", item.mcc, item.merchant, item.occurred_on, item.amount, float(score), "isolated multivariate transaction")
        for item, label, score in zip(current, labels, scores, strict=True) if label == -1
    ]
