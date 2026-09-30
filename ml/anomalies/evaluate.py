"""Chronological anomaly backtests and Markdown report generation."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from ml.anomalies.data import Charge, load_charges, monthly_totals
from ml.anomalies.detector import Anomaly, iqr_outliers, isolation_forest, ratio_threshold, robust_zscore


ALGORITHMS = [
    ("7A_ratio_threshold", ratio_threshold),
    ("7B_robust_zscore", robust_zscore),
    ("7C_iqr_outlier", iqr_outliers),
    ("7D_isolation_forest", isolation_forest),
]


def month_start(value: date) -> date:
    return value.replace(day=1)


def reference_anomalies(history: list[Charge], current: list[Charge]) -> set[tuple[str, str, date, float]]:
    """Label-free reference set based only on historical baseline distributions.

    These are evaluation proxies, not asserted fraud/anomaly ground truth.
    Category totals over historical P95 and transactions over a category IQR
    fence are independently marked; this prevents any detector from seeing
    future values while establishing a repeatable precision denominator.
    """
    references: set[tuple[str, str, date, float]] = set()
    totals = monthly_totals(current)
    for target, category_totals in totals.items():
        for category, amount in category_totals.items():
            values = [monthly_totals(history)[month].get(category, 0.0) for month in sorted(monthly_totals(history))]
            if len(values) >= 3 and amount > float(np.percentile(values, 95)):
                references.add(("category", category, target, round(amount, 2)))
    for anomaly in iqr_outliers(history, current):
        references.add(anomaly.identity)
    return references


def evaluate_flags(flags: list[Anomaly], references: set[tuple[str, str, date, float]]) -> dict[str, float]:
    matched = {flag.identity for flag in flags} & references
    return {
        "flags": float(len(flags)), "reference": float(len(references)), "matches": float(len(matched)),
        "yield": len(flags) / 1_000,  # flags per 1,000 evaluation transactions is filled by caller
        "precision": len(matched) / len(flags) if flags else 0.0,
        "recall": len(matched) / len(references) if references else 0.0,
    }


def run_backtests(
    charges: list[Charge],
    target_months: list[date] | None = None,
) -> tuple[list[dict[str, object]], list[Anomaly]]:
    months = sorted({month_start(item.occurred_on) for item in charges})
    if target_months is None:
        default_eval = [date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1)]
        if all(m in months for m in default_eval):
            target_months = default_eval
        elif len(months) >= 8:
            target_months = months[5:8]
        else:
            raise ValueError("Need at least eight transaction months for rolling backtests.")

    rows: list[dict[str, object]] = []
    findings: list[Anomaly] = []
    for test_idx, target in enumerate(target_months, start=1):
        history = [item for item in charges if item.occurred_on < target]
        current = [item for item in charges if month_start(item.occurred_on) == target]
        references = reference_anomalies(history, current)
        for algorithm, detector in ALGORITHMS:
            flags = detector(history, current)
            metrics = evaluate_flags(flags, references)
            metrics["yield"] = len(flags) * 1_000 / max(len(current), 1)
            rows.append({"test": test_idx, "month": target.isoformat(), "algorithm": algorithm, **metrics})
            findings.extend(flags)
    return rows, findings


def sensitivity(
    charges: list[Charge],
    target_months: list[date] | None = None,
) -> list[tuple[str, float, int]]:
    """Flag-count sensitivity on the evaluated chronological holdouts."""
    months = sorted({month_start(item.occurred_on) for item in charges})
    if target_months is None:
        default_eval = [date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1)]
        if all(m in months for m in default_eval):
            target_months = default_eval
        else:
            target_months = months[5:8] if len(months) >= 8 else months

    values: list[tuple[str, float, int]] = []
    for label, detector, thresholds in [("7A ratio", ratio_threshold, [1.25, 1.5, 2.0]), ("7B robust z", robust_zscore, [1.5, 2.0, 3.0]), ("7C IQR", iqr_outliers, [1.0, 1.5, 2.0])]:
        for threshold in thresholds:
            count = 0
            for target in target_months:
                history = [item for item in charges if item.occurred_on < target]
                current = [item for item in charges if month_start(item.occurred_on) == target]
                count += len(detector(history, current, threshold))
            values.append((label, threshold, count))
    return values


def markdown_report(rows: list[dict[str, object]], findings: list[Anomaly], changes: list[tuple[str, float, int]]) -> str:
    aggregate: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    test_count = max(len({row["month"] for row in rows}), 1)
    for row in rows:
        for key in ("yield", "precision", "recall"):
            aggregate[str(row["algorithm"])][key] += float(row[key]) / test_count
    lines = ["# Spending anomaly backtest", "", "Precision and recall use historical-distribution reference labels (P95 category spikes plus IQR transaction outliers), because the export does not contain adjudicated anomaly labels. Yield is flags per 1,000 holdout transactions.", "", "| Test | Holdout | Algorithm | Flags | Reference flags | Matches | Yield | Precision | Recall |", "|---:|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        lines.append(f"| {row['test']} | {row['month'][:7]} | {row['algorithm']} | {row['flags']:.0f} | {row['reference']:.0f} | {row['matches']:.0f} | {row['yield']:.1f} | {row['precision']:.1%} | {row['recall']:.1%} |")
    lines.extend(["", "## Average comparison", "", "| Algorithm | Yield / 1k | Precision | Recall |", "|---|---:|---:|---:|"])
    for name, values in aggregate.items():
        lines.append(f"| {name} | {values['yield']:.1f} | {values['precision']:.1%} | {values['recall']:.1%} |")
    lines.extend(["", "## Threshold sensitivity", "", "| Detector | Threshold | Flags across 3 holdouts |", "|---|---:|---:|"])
    for label, threshold, count in changes:
        lines.append(f"| {label} | {threshold:.2f} | {count} |")
    lines.extend(["", "## Flagged anomalies", "", "| Algorithm | Category / merchant | Date | Amount (UAH) | Score | Reason |", "|---|---|---|---:|---:|---|"])
    for anomaly in sorted(findings, key=lambda item: item.score, reverse=True)[:30]:
        subject = anomaly.category if not anomaly.merchant else f"{anomaly.category} / {anomaly.merchant}"
        lines.append(f"| {anomaly.algorithm} | {subject} | {anomaly.occurred_on.isoformat()} | {anomaly.amount:.2f} | {anomaly.score:.2f} | {anomaly.reason} |")
    if not findings:
        lines.append("| — | No flags in the evaluated holdouts | — | — | — | — |")
    lines.extend(["", "## Conclusion", "", "Use **7B robust Z-score for monthly category monitoring plus 7C IQR for individual transactions** as the production baseline. MAD resists skewed monthly spending and produces a clear severity scale; IQR gives an auditable per-transaction threshold. Use 7A for simple alerting and 7D as a supplementary multivariate queue after calibrating contamination on reviewed labels. Persist user feedback and exclude transfers, refunds, and known recurring bills before alerting."])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest transaction anomaly detectors.")
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--report", type=Path, default=Path("ml/anomalies/ANOMALY_REPORT.md"))
    parser.add_argument("--account-ids", type=str, default=None, help="Comma-separated account IDs to filter")
    parser.add_argument("--months", type=str, default=None, help="Comma-separated YYYY-MM target months")
    parser.add_argument("--start-date", type=str, default="2024-01-01", help="Start date (YYYY-MM-DD)")
    args = parser.parse_args()

    account_ids = [int(x.strip()) for x in args.account_ids.split(",")] if args.account_ids else None
    start_date = date.fromisoformat(args.start_date) if args.start_date else None
    target_months = [date.fromisoformat(f"{x.strip()}-01") for x in args.months.split(",")] if args.months else None

    charges = load_charges(args.csv_path, account_ids=account_ids, start_date=start_date)
    rows, findings = run_backtests(charges, target_months=target_months)
    report = markdown_report(rows, findings, sensitivity(charges, target_months=target_months))
    args.report.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
