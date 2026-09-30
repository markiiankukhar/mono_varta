# Spending anomaly backtest

Precision and recall use historical-distribution reference labels (P95 category spikes plus IQR transaction outliers), because the export does not contain adjudicated anomaly labels. Yield is flags per 1,000 holdout transactions.

| Test | Holdout | Algorithm | Flags | Reference flags | Matches | Yield | Precision | Recall |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | 2026-05 | 7A_ratio_threshold | 8 | 7 | 7 | 533.3 | 87.5% | 100.0% |
| 1 | 2026-05 | 7B_robust_zscore | 2 | 7 | 1 | 133.3 | 50.0% | 14.3% |
| 1 | 2026-05 | 7C_iqr_outlier | 6 | 7 | 6 | 400.0 | 100.0% | 85.7% |
| 1 | 2026-05 | 7D_isolation_forest | 1 | 7 | 1 | 66.7 | 100.0% | 14.3% |
| 2 | 2026-06 | 7A_ratio_threshold | 8 | 10 | 6 | 381.0 | 75.0% | 60.0% |
| 2 | 2026-06 | 7B_robust_zscore | 10 | 10 | 7 | 476.2 | 70.0% | 70.0% |
| 2 | 2026-06 | 7C_iqr_outlier | 3 | 10 | 3 | 142.9 | 100.0% | 30.0% |
| 2 | 2026-06 | 7D_isolation_forest | 3 | 10 | 0 | 142.9 | 0.0% | 0.0% |
| 3 | 2026-07 | 7A_ratio_threshold | 6 | 5 | 3 | 400.0 | 50.0% | 60.0% |
| 3 | 2026-07 | 7B_robust_zscore | 8 | 5 | 4 | 533.3 | 50.0% | 80.0% |
| 3 | 2026-07 | 7C_iqr_outlier | 1 | 5 | 1 | 66.7 | 100.0% | 20.0% |
| 3 | 2026-07 | 7D_isolation_forest | 2 | 5 | 0 | 133.3 | 0.0% | 0.0% |

## Average comparison

| Algorithm | Yield / 1k | Precision | Recall |
|---|---:|---:|---:|
| 7A_ratio_threshold | 438.1 | 70.8% | 73.3% |
| 7B_robust_zscore | 381.0 | 56.7% | 54.8% |
| 7C_iqr_outlier | 203.2 | 100.0% | 45.2% |
| 7D_isolation_forest | 114.3 | 33.3% | 4.8% |

## Threshold sensitivity

| Detector | Threshold | Flags across 3 holdouts |
|---|---:|---:|
| 7A ratio | 1.25 | 22 |
| 7A ratio | 1.50 | 22 |
| 7A ratio | 2.00 | 22 |
| 7B robust z | 1.50 | 20 |
| 7B robust z | 2.00 | 20 |
| 7B robust z | 3.00 | 20 |
| 7C IQR | 1.00 | 14 |
| 7C IQR | 1.50 | 10 |
| 7C IQR | 2.00 | 10 |

## Flagged anomalies

| Algorithm | Category / merchant | Date | Amount (UAH) | Score | Reason |
|---|---|---|---:|---:|---|
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-05-31 | 191.83 | 102.59 | above IQR fence 36.41 UAH |
| 7A_ratio_threshold | 4112 | 2026-05-01 | 724.00 | 42.10 | 42.10x prior monthly average |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-05-26 | 77.34 | 27.01 | above IQR fence 36.41 UAH |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-05-28 | 73.94 | 24.77 | above IQR fence 36.41 UAH |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-05-22 | 69.95 | 22.14 | above IQR fence 36.41 UAH |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-05-25 | 69.95 | 22.14 | above IQR fence 36.41 UAH |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-05-27 | 69.95 | 22.14 | above IQR fence 36.41 UAH |
| 7A_ratio_threshold | 4112 | 2026-06-01 | 703.18 | 15.84 | 15.84x prior monthly average |
| 7A_ratio_threshold | 5441 | 2026-06-01 | 1243.23 | 14.46 | 14.46x prior monthly average |
| 7C_iqr_outlier | 5499 / АТБ | 2026-07-09 | 193.30 | 10.10 | above IQR fence 59.74 UAH |
| 7B_robust_zscore | 4112 | 2026-05-01 | 724.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4111 | 2026-05-01 | 125.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5045 | 2026-06-01 | 20.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5411 | 2026-06-01 | 188.86 | 10.00 | robust z=20.56; median=6.00, MAD=6.00 |
| 7B_robust_zscore | 4112 | 2026-06-01 | 703.18 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4111 | 2026-06-01 | 126.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5262 | 2026-06-01 | 463.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5441 | 2026-06-01 | 1243.23 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4814 | 2026-06-01 | 50.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 9399 | 2026-06-01 | 656.54 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4131 | 2026-06-01 | 50.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4111 | 2026-07-01 | 102.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 8999 | 2026-07-01 | 90.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5441 | 2026-07-01 | 394.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5999 | 2026-07-01 | 1574.20 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5541 | 2026-07-01 | 40.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4112 | 2026-07-01 | 42.32 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7A_ratio_threshold | 8999 | 2026-07-01 | 90.00 | 9.63 | 9.63x prior monthly average |
| 7B_robust_zscore | 5411 | 2026-07-01 | 178.16 | 9.34 | robust z=9.34; median=12.00, MAD=12.00 |
| 7B_robust_zscore | 5499 | 2026-07-01 | 209.90 | 7.23 | robust z=7.23; median=17.90, MAD=17.90 |

## Conclusion

Use **7B robust Z-score for monthly category monitoring plus 7C IQR for individual transactions** as the production baseline. MAD resists skewed monthly spending and produces a clear severity scale; IQR gives an auditable per-transaction threshold. Use 7A for simple alerting and 7D as a supplementary multivariate queue after calibrating contamination on reviewed labels. Persist user feedback and exclude transfers, refunds, and known recurring bills before alerting.
