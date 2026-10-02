# Next-month spending forecast backtest

Metrics use the monthly total and each MCC category (amounts in UAH); lower is better.

| Test | Target month | Model | Predicted total | Actual total | MAE | RMSE | MAPE |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | 2026-06 | historical_average | 1873.55 | 3721.81 | 344.62 | 613.63 | 101.3% |
| 1 | 2026-06 | weekday_weighted_3m | 1395.48 | 3721.81 | 335.31 | 679.71 | 81.3% |
| 1 | 2026-06 | ridge | 1009.44 | 3721.81 | 361.06 | 753.90 | 76.2% |
| 1 | 2026-06 | gradient_boosting | 1225.58 | 3721.81 | 344.52 | 707.03 | 78.8% |
| 2 | 2026-07 | historical_average | 2181.59 | 2660.58 | 202.29 | 427.62 | 404.8% |
| 2 | 2026-07 | weekday_weighted_3m | 2274.13 | 2660.58 | 186.32 | 394.78 | 274.8% |
| 2 | 2026-07 | ridge | 2544.67 | 2660.58 | 189.66 | 380.59 | 160.2% |
| 2 | 2026-07 | gradient_boosting | 3186.27 | 2660.58 | 236.71 | 416.87 | 228.9% |
| 3 | 2026-08 | historical_average | 2250.02 | 679.20 | 188.33 | 395.33 | 208.6% |
| 3 | 2026-08 | weekday_weighted_3m | 2476.55 | 679.20 | 216.42 | 454.41 | 104.9% |
| 3 | 2026-08 | ridge | 2816.45 | 679.20 | 240.58 | 500.93 | 133.1% |
| 3 | 2026-08 | gradient_boosting | 2937.34 | 679.20 | 257.92 | 587.99 | 108.1% |

## Three-test average

| Model | MAE | RMSE | MAPE |
|---|---:|---:|---:|
| historical_average | 245.08 | 478.86 | 238.2% |
| weekday_weighted_3m | 246.02 | 509.63 | 153.7% |
| ridge | 263.77 | 545.14 | 123.2% |
| gradient_boosting | 279.72 | 570.63 | 138.6% |

## Conclusion

**historical_average** is most accurate by average MAE across the three rolling tests. The formulas are stable with only a few months of history, while regression models can capture lag and calendar effects but have very few category-month training examples in this export. Improve the winner by collecting at least 12–24 complete months, mapping MCCs to product categories, separating transfers/refunds from discretionary spend, and adding recurring-payment and merchant features.
