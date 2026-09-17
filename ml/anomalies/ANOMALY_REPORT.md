# Spending anomaly backtest

Precision and recall use historical-distribution reference labels (P95 category spikes plus IQR transaction outliers), because the export does not contain adjudicated anomaly labels. Yield is flags per 1,000 holdout transactions.

| Test | Holdout | Algorithm | Flags | Reference flags | Matches | Yield | Precision | Recall |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | 2026-06 | 7A_ratio_threshold | 5 | 10 | 5 | 238.1 | 100.0% | 50.0% |
| 1 | 2026-06 | 7B_robust_zscore | 7 | 10 | 7 | 333.3 | 100.0% | 70.0% |
| 1 | 2026-06 | 7C_iqr_outlier | 3 | 10 | 3 | 142.9 | 100.0% | 30.0% |
| 1 | 2026-06 | 7D_isolation_forest | 3 | 10 | 0 | 142.9 | 0.0% | 0.0% |
| 2 | 2026-07 | 7A_ratio_threshold | 2 | 5 | 2 | 133.3 | 100.0% | 40.0% |
| 2 | 2026-07 | 7B_robust_zscore | 5 | 5 | 4 | 333.3 | 80.0% | 80.0% |
| 2 | 2026-07 | 7C_iqr_outlier | 1 | 5 | 1 | 66.7 | 100.0% | 20.0% |
| 2 | 2026-07 | 7D_isolation_forest | 1 | 5 | 0 | 66.7 | 0.0% | 0.0% |
| 3 | 2026-08 | 7A_ratio_threshold | 1 | 1 | 0 | 76.9 | 0.0% | 0.0% |
| 3 | 2026-08 | 7B_robust_zscore | 4 | 1 | 1 | 307.7 | 25.0% | 100.0% |
| 3 | 2026-08 | 7C_iqr_outlier | 0 | 1 | 0 | 0.0 | 0.0% | 0.0% |
| 3 | 2026-08 | 7D_isolation_forest | 1 | 1 | 0 | 76.9 | 0.0% | 0.0% |

## Average comparison

| Algorithm | Yield / 1k | Precision | Recall |
|---|---:|---:|---:|
| 7A_ratio_threshold | 149.5 | 66.7% | 30.0% |
| 7B_robust_zscore | 324.8 | 68.3% | 83.3% |
| 7C_iqr_outlier | 69.8 | 66.7% | 16.7% |
| 7D_isolation_forest | 95.5 | 0.0% | 0.0% |

## Threshold sensitivity

| Detector | Threshold | Flags across 3 holdouts |
|---|---:|---:|
| 7A ratio | 1.25 | 9 |
| 7A ratio | 1.50 | 8 |
| 7A ratio | 2.00 | 8 |
| 7B robust z | 1.50 | 16 |
| 7B robust z | 2.00 | 16 |
| 7B robust z | 3.00 | 15 |
| 7C IQR | 1.00 | 4 |
| 7C IQR | 1.50 | 4 |
| 7C IQR | 2.00 | 4 |

## Flagged anomalies

| Algorithm | Category / merchant | Date | Amount (UAH) | Score | Reason |
|---|---|---|---:|---:|---|
| 7C_iqr_outlier | 5499 / АТБ | 2026-07-09 | 193.30 | 21.23 | above IQR fence 44.51 UAH |
| 7A_ratio_threshold | 5441 | 2026-06-01 | 1243.23 | 18.50 | 18.50x prior monthly average |
| 7B_robust_zscore | 5045 | 2026-06-01 | 20.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5262 | 2026-06-01 | 463.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5441 | 2026-06-01 | 1243.23 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4814 | 2026-06-01 | 50.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 9399 | 2026-06-01 | 656.54 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 4131 | 2026-06-01 | 50.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 8999 | 2026-07-01 | 90.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5499 | 2026-07-01 | 209.90 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5441 | 2026-07-01 | 394.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5999 | 2026-07-01 | 1574.20 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5541 | 2026-07-01 | 40.00 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5399 | 2026-08-01 | 152.60 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5499 | 2026-08-01 | 68.90 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7B_robust_zscore | 5912 | 2026-08-01 | 307.70 | 10.00 | robust z=inf; median=0.00, MAD=0.00 |
| 7A_ratio_threshold | 5499 | 2026-07-01 | 209.90 | 6.53 | 6.53x prior monthly average |
| 7B_robust_zscore | 4112 | 2026-06-01 | 703.18 | 5.16 | robust z=5.16; median=136.90, MAD=74.00 |
| 7A_ratio_threshold | 5912 | 2026-08-01 | 307.70 | 4.73 | 4.73x prior monthly average |
| 7A_ratio_threshold | 5499 / АТБ | 2026-07-09 | 193.30 | 4.36 | above category P95 (44.38 UAH) |
| 7A_ratio_threshold | 4112 | 2026-06-01 | 703.18 | 3.13 | 3.13x prior monthly average |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-06-16 | 210.47 | 2.39 | above IQR fence 124.18 UAH |
| 7B_robust_zscore | 4111 | 2026-08-01 | 50.00 | 2.20 | robust z=-2.20; median=125.00, MAD=23.00 |
| 7A_ratio_threshold | 4112 / Укрзалізниця | 2026-06-16 | 210.47 | 2.16 | above category P95 (97.61 UAH) |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-06-13 | 199.67 | 2.09 | above IQR fence 124.18 UAH |
| 7A_ratio_threshold | 4112 / Укрзалізниця | 2026-06-13 | 199.67 | 2.05 | above category P95 (97.61 UAH) |
| 7A_ratio_threshold | 4112 / Укрзалізниця | 2026-06-06 | 152.62 | 1.56 | above category P95 (97.61 UAH) |
| 7C_iqr_outlier | 4112 / Укрзалізниця | 2026-06-06 | 152.62 | 0.79 | above IQR fence 124.18 UAH |
| 7D_isolation_forest | 5411 / АТБ | 2026-06-29 | 3.16 | 0.62 | isolated multivariate transaction |
| 7D_isolation_forest | 5441 / SWEET LIFE BEST DESSERTS | 2026-06-29 | 633.03 | 0.62 | isolated multivariate transaction |

## Conclusion

Use **7B robust Z-score for monthly category monitoring plus 7C IQR for individual transactions** as the production baseline. MAD resists skewed monthly spending and produces a clear severity scale; IQR gives an auditable per-transaction threshold. Use 7A for simple alerting and 7D as a supplementary multivariate queue after calibrating contamination on reviewed labels. Persist user feedback and exclude transfers, refunds, and known recurring bills before alerting.
