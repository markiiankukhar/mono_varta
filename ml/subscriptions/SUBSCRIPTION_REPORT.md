# Recurring-payment detection backtest

A holdout month is predicted from all prior transactions. Because the export has no subscription labels, a same normalised merchant key in the holdout month is the observable ground truth proxy. Amount/date MAE cover matched predictions only.

| Test | Holdout | Algorithm | Predictions | Holdout charges | Matches | Precision | Recall | Amount MAE (UAH) | Date MAE (days) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2026-05 | 6A_rule_heuristic | 0 | 15 | 0 | 0.0% | 0.0% | 0.00 | 0.00 |
| 1 | 2026-05 | 6B_interval_statistics | 6 | 15 | 1 | 16.7% | 6.7% | 0.68 | 0.00 |
| 1 | 2026-05 | 6D_dbscan | 1 | 15 | 1 | 100.0% | 6.7% | 0.51 | 0.00 |
| 2 | 2026-06 | 6A_rule_heuristic | 0 | 21 | 0 | 0.0% | 0.0% | 0.00 | 0.00 |
| 2 | 2026-06 | 6B_interval_statistics | 6 | 21 | 3 | 50.0% | 14.3% | 71.01 | 12.00 |
| 2 | 2026-06 | 6D_dbscan | 0 | 21 | 0 | 0.0% | 0.0% | 0.00 | 0.00 |
| 3 | 2026-07 | 6A_rule_heuristic | 0 | 15 | 0 | 0.0% | 0.0% | 0.00 | 0.00 |
| 3 | 2026-07 | 6B_interval_statistics | 5 | 15 | 2 | 40.0% | 13.3% | 6.92 | 17.00 |
| 3 | 2026-07 | 6D_dbscan | 0 | 15 | 0 | 0.0% | 0.0% | 0.00 | 0.00 |

## Three-test average

| Algorithm | Precision | Recall | Amount MAE (UAH) | Date MAE (days) |
|---|---:|---:|---:|---:|
| 6A_rule_heuristic | 0.0% | 0.0% | 0.00 | 0.00 |
| 6B_interval_statistics | 35.6% | 11.4% | 26.20 | 9.67 |
| 6D_dbscan | 33.3% | 2.2% | 0.17 | 0.00 |

## Conclusion

**6B_interval_statistics** wins this export's proxy score. 6A is easiest to audit and deliberately strict; 6B supports weekly, biweekly, monthly, and annual schedules with an interpretable CV confidence; 6D tolerates variable bill amounts and merchant-name variants but needs more observations and parameter monitoring. In production, store confirmed subscription feedback, use canonical merchant IDs rather than description text, exclude transfers/top-ups, and alert only above a calibrated confidence threshold.
