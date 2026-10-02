# Next-month spending forecasts

This package forecasts outgoing transactions from a Monobank public CSV. It
uses negative `amount` values only, converts minor units to UAH, and treats MCC
as the category because the export has no category-name column.

Run the requested rolling evaluation with:

```bash
.venv/bin/python -m ml.forecasting.evaluate /path/to/public_transactions_export.csv
```

The harness evaluates chronological months 6, 7, and 8 using respectively 5,
6, and 7 preceding months. It writes `ml/FORECAST_REPORT.md` with each run,
the average comparison table, and a data-driven winner.

Models:

- `historical_average`: mean monthly spending by MCC category.
- `weekday_weighted_3m`: trailing-three-month weekday spending rate projected
  onto the target month's calendar.
- `ridge` and `gradient_boosting`: scikit-learn regressors using category,
  lag-1, lag-2, three-month rolling average, month seasonality, month length,
  and weekday composition.
