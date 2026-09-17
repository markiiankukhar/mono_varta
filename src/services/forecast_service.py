"""Next-month spend forecasting (ARIMA on log-transformed, IQR-cleaned history).

Single entry point: `forecast_next_month(history)`. Given a chronological list of
past monthly spend totals, it returns the predicted spend for the following month
plus an 80% prediction interval. It is unit-agnostic — pass amounts in whatever
unit you already use (the monthly report uses kopiykas) and results come back in
the same unit.

The model was selected and tuned in the ml/01_spend_forecast experiments:
ARIMA(p,d,q) fit on log1p(spend) with AIC order selection, trained on
IQR-winsorized history (to blunt one-off spikes). See that subproject for the
full comparison. This module has no plotting, DB access, or CLI — callers (e.g.
the PDF report) pass in the series and render the result themselves.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import warnings

import numpy as np

# ARIMA order search grid (p, d, q). Small on purpose: monthly spend is short and
# noisy, so low orders generalize best (validated in ml/01_spend_forecast).
_ORDER_GRID = list(product((0, 1, 2), (0, 1), (0, 1, 2)))
_IQR_K = 1.5
_MIN_MONTHS_FOR_ARIMA = 6  # below this, fall back to a trailing mean


@dataclass
class Forecast:
    """Result of a next-month forecast (same unit as the input history)."""

    point: float          # predicted spend for the next month
    lower: float          # lower bound of the prediction interval
    upper: float          # upper bound of the prediction interval
    method: str           # "arima" or the fallback used ("mean"/"last"/"empty")


def _winsorize(values: np.ndarray, k: float = _IQR_K) -> np.ndarray:
    """Clip values to their IQR fence (caps outliers without dropping points)."""
    q1, q3 = np.percentile(values, 25), np.percentile(values, 75)
    iqr = q3 - q1
    lo, hi = max(q1 - k * iqr, 0.0), q3 + k * iqr
    return np.clip(values, lo, hi)


def forecast_next_month(history, alpha: float = 0.2) -> Forecast:
    """Forecast next month's spend from a chronological history of monthly totals.

    Args:
        history: sequence of past monthly spend totals, oldest first. Values must
            be non-negative and in a single unit (e.g. kopiykas). NaNs/None are
            dropped. Order matters (chronological).
        alpha: significance for the prediction interval (0.2 → 80% interval).

    Returns:
        Forecast with `point`, `lower`, `upper` (same unit as input) and `method`.
        For very short/degenerate histories it falls back to a trailing mean or
        the last value rather than raising.
    """
    y = np.asarray([v for v in history if v is not None and np.isfinite(v)], dtype=float)
    y = np.clip(y, 0.0, None)

    if y.size == 0:
        return Forecast(point=0.0, lower=0.0, upper=0.0, method="empty")
    if y.size < _MIN_MONTHS_FOR_ARIMA:
        # Not enough history to fit ARIMA reliably: use a trailing mean.
        window = min(3, y.size)
        point = float(np.mean(y[-window:]))
        spread = float(np.std(y)) if y.size > 1 else 0.0
        z = _norm_ppf(1 - alpha / 2)
        return Forecast(point=point, lower=max(point - z * spread, 0.0),
                        upper=point + z * spread, method="mean")

    cleaned = _winsorize(y, _IQR_K)
    z = np.log1p(cleaned)

    fit = _fit_best_arima(z)
    if fit is None:
        point = float(y[-1])
        return Forecast(point=point, lower=point, upper=point, method="last")

    fc = fit.get_forecast(1)
    point = float(np.expm1(fc.predicted_mean[0]))
    ci = fc.conf_int(alpha=alpha)[0]
    lower, upper = float(np.expm1(ci[0])), float(np.expm1(ci[1]))
    return Forecast(point=max(point, 0.0), lower=max(lower, 0.0), upper=upper, method="arima")


def _fit_best_arima(z: np.ndarray):
    """Fit ARIMA over the grid on (log-transformed) series z; best by AIC."""
    from statsmodels.tsa.arima.model import ARIMA

    best_aic, best_fit = np.inf, None
    # statsmodels emits convergence/estimation warnings on short, noisy monthly
    # series; they are expected and non-fatal, so silence them just here rather
    # than globally, to keep the app logs clean without affecting other code.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for order in _ORDER_GRID:
            try:
                fit = ARIMA(z, order=order).fit()
            except Exception:
                continue
            if np.isfinite(fit.aic) and fit.aic < best_aic:
                best_aic, best_fit = fit.aic, fit
    return best_fit


def _norm_ppf(p: float) -> float:
    """Standard-normal quantile (scipy ships with statsmodels)."""
    from scipy.stats import norm

    return float(norm.ppf(p))
