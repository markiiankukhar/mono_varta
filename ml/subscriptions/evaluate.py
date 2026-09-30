"""Rolling evaluation for recurring-charge detection and prediction.

Example:
    .venv/bin/python -m ml.subscriptions.evaluate /path/to/export.csv
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
from pathlib import Path

from ml.subscriptions.data import Charge, load_charges
from ml.subscriptions.detector import (
    RecurringPrediction,
    dbscan_predictions,
    heuristic_predictions,
    interval_stat_predictions,
)


ALGORITHMS = [
    ("6A_rule_heuristic", heuristic_predictions),
    ("6B_interval_statistics", interval_stat_predictions),
    ("6D_dbscan", dbscan_predictions),
]


def month_start(value: date) -> date:
    return value.replace(day=1)


def evaluate_predictions(predictions: list[RecurringPrediction], actual: list[Charge]) -> dict[str, float]:
    """Match each prediction to one same-key charge in the next holdout month."""
    unused = set(range(len(actual)))
    matches: list[tuple[RecurringPrediction, Charge]] = []
    for prediction in predictions:
        candidates = [index for index in unused if actual[index].key == prediction.key]
        if not candidates:
            continue
        best = min(candidates, key=lambda index: abs((actual[index].occurred_on - prediction.next_date).days))
        # A cadence-aware 40-day upper bound avoids scoring a later unrelated charge as a hit.
        if abs((actual[best].occurred_on - prediction.next_date).days) <= 40:
            unused.remove(best)
            matches.append((prediction, actual[best]))
    precision = len(matches) / len(predictions) if predictions else 0.0
    # Observable positives are same-key next-month charges; this is a conservative proxy because
    # transaction exports have no subscription labels.
    recall = len(matches) / len(actual) if actual else 0.0
    return {
        "predictions": float(len(predictions)), "actual_charges": float(len(actual)), "matches": float(len(matches)),
        "precision": precision, "recall": recall,
        "amount_mae": sum(abs(pred.predicted_amount - truth.amount) for pred, truth in matches) / len(matches) if matches else 0.0,
        "date_mae_days": sum(abs((pred.next_date - truth.occurred_on).days) for pred, truth in matches) / len(matches) if matches else 0.0,
    }


def run_backtests(
    charges: list[Charge],
    target_months: list[date] | None = None,
) -> list[dict[str, object]]:
    months = sorted({month_start(charge.occurred_on) for charge in charges})
    if target_months is None:
        default_eval = [date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1)]
        if all(m in months for m in default_eval):
            target_months = default_eval
        elif len(months) >= 8:
            target_months = months[5:8]
        else:
            raise ValueError("Need at least eight transaction months for the three rolling backtests.")

    rows: list[dict[str, object]] = []
    for test_idx, target in enumerate(target_months, start=1):
        history = [charge for charge in charges if charge.occurred_on < target]
        actual = [charge for charge in charges if month_start(charge.occurred_on) == target]
        for algorithm, detector in ALGORITHMS:
            prediction = detector(history)
            result = evaluate_predictions(prediction, actual)
            rows.append({"test": test_idx, "month": target.isoformat(), "algorithm": algorithm, **result})
    return rows


def markdown_report(rows: list[dict[str, object]]) -> str:
    summary: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    test_count = max(len({row["month"] for row in rows}), 1)
    for row in rows:
        for key in ("precision", "recall", "amount_mae", "date_mae_days"):
            summary[str(row["algorithm"])][key] += float(row[key]) / test_count
    winner = max(summary, key=lambda name: (summary[name]["precision"] + summary[name]["recall"], -summary[name]["date_mae_days"]))
    lines = [
        "# Recurring-payment detection backtest", "",
        "A holdout month is predicted from all prior transactions. Because the export has no subscription labels, a same normalised merchant key in the holdout month is the observable ground truth proxy. Amount/date MAE cover matched predictions only.", "",
        "| Test | Holdout | Algorithm | Predictions | Holdout charges | Matches | Precision | Recall | Amount MAE (UAH) | Date MAE (days) |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(f"| {row['test']} | {row['month'][:7]} | {row['algorithm']} | {row['predictions']:.0f} | {row['actual_charges']:.0f} | {row['matches']:.0f} | {row['precision']:.1%} | {row['recall']:.1%} | {row['amount_mae']:.2f} | {row['date_mae_days']:.2f} |")
    lines.extend(["", "## Three-test average", "", "| Algorithm | Precision | Recall | Amount MAE (UAH) | Date MAE (days) |", "|---|---:|---:|---:|---:|"])
    for algorithm, values in summary.items():
        lines.append(f"| {algorithm} | {values['precision']:.1%} | {values['recall']:.1%} | {values['amount_mae']:.2f} | {values['date_mae_days']:.2f} |")
    lines.extend(["", "## Conclusion", "", f"**{winner}** wins this export's proxy score. 6A is easiest to audit and deliberately strict; 6B supports weekly, biweekly, monthly, and annual schedules with an interpretable CV confidence; 6D tolerates variable bill amounts and merchant-name variants but needs more observations and parameter monitoring. In production, store confirmed subscription feedback, use canonical merchant IDs rather than description text, exclude transfers/top-ups, and alert only above a calibrated confidence threshold."])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest recurring-payment detection.")
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--report", type=Path, default=Path("ml/subscriptions/SUBSCRIPTION_REPORT.md"))
    parser.add_argument("--account-ids", type=str, default=None, help="Comma-separated account IDs to filter")
    parser.add_argument("--months", type=str, default=None, help="Comma-separated YYYY-MM target months")
    parser.add_argument("--start-date", type=str, default="2024-01-01", help="Start date (YYYY-MM-DD)")
    args = parser.parse_args()

    account_ids = [int(x.strip()) for x in args.account_ids.split(",")] if args.account_ids else None
    start_date = date.fromisoformat(args.start_date) if args.start_date else None
    target_months = [date.fromisoformat(f"{x.strip()}-01") for x in args.months.split(",")] if args.months else None

    charges = load_charges(args.csv_path, account_ids=account_ids, start_date=start_date)
    report = markdown_report(run_backtests(charges, target_months=target_months))
    args.report.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
