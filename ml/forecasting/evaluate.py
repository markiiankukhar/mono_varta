"""Run the three specified rolling next-month-spending backtests.

Example:
    .venv/bin/python -m ml.evaluate /path/to/public_transactions_export.csv
"""

from __future__ import annotations

import argparse
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

from ml.forecasting.data import Expense, available_months, load_expenses, monthly_category_totals
from ml.forecasting.models import HistoricalAverage, SklearnRegressor, WeekdayWeighted


def metric_row(predicted: dict[str, float], actual: dict[str, float]) -> dict[str, float]:
    """Metrics over total plus every category appearing in forecast or actual."""
    predictions = [sum(predicted.values())]
    actuals = [sum(actual.values())]
    for category in sorted(set(predicted) | set(actual)):
        predictions.append(predicted.get(category, 0.0))
        actuals.append(actual.get(category, 0.0))
    errors = [abs(prediction - truth) for prediction, truth in zip(predictions, actuals, strict=True)]
    return {
        "predicted_total": predictions[0],
        "actual_total": actuals[0],
        "MAE": sum(errors) / len(errors),
        "RMSE": math.sqrt(sum(error**2 for error in errors) / len(errors)),
        "MAPE": 100 * sum(error / truth for error, truth in zip(errors, actuals, strict=True) if truth > 0)
        / max(sum(truth > 0 for truth in actuals), 1),
    }


def run_backtests(expenses: list[Expense]) -> list[dict[str, object]]:
    months = available_months(expenses)
    if len(months) < 8:
        raise ValueError(f"Need at least eight transaction months; found {len(months)}.")
    # The stated protocol maps test 1/2/3 to chronological months 6/7/8.
    evaluation_months = months[:8]
    totals = monthly_category_totals(expenses)
    models = [HistoricalAverage(), WeekdayWeighted(), SklearnRegressor("ridge"), SklearnRegressor("gradient_boosting")]
    results: list[dict[str, object]] = []
    for target_index in range(5, 8):
        target = evaluation_months[target_index]
        history = [item for item in expenses if item.occurred_on < target]
        actual = totals[target]
        for model in models:
            metrics = metric_row(model.predict(history, target), actual)
            results.append({"test": target_index - 4, "month": target.isoformat(), "model": model.name, **metrics})
    return results


def markdown_report(results: list[dict[str, object]]) -> str:
    aggregates: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for row in results:
        for key in ("MAE", "RMSE", "MAPE"):
            aggregates[str(row["model"])][key] += float(row[key]) / 3
    ordered = sorted(aggregates, key=lambda model: aggregates[model]["MAE"])
    lines = [
        "# Next-month spending forecast backtest",
        "",
        "Metrics use the monthly total and each MCC category (amounts in UAH); lower is better.",
        "",
        "| Test | Target month | Model | Predicted total | Actual total | MAE | RMSE | MAPE |",
        "|---:|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in results:
        lines.append(
            f"| {row['test']} | {row['month'][:7]} | {row['model']} | {row['predicted_total']:.2f} | "
            f"{row['actual_total']:.2f} | {row['MAE']:.2f} | {row['RMSE']:.2f} | {row['MAPE']:.1f}% |"
        )
    lines.extend(["", "## Three-test average", "", "| Model | MAE | RMSE | MAPE |", "|---|---:|---:|---:|"])
    for model in ordered:
        value = aggregates[model]
        lines.append(f"| {model} | {value['MAE']:.2f} | {value['RMSE']:.2f} | {value['MAPE']:.1f}% |")
    winner = ordered[0]
    lines.extend([
        "",
        "## Conclusion",
        "",
        f"**{winner}** is most accurate by average MAE across the three rolling tests. "
        "The formulas are stable with only a few months of history, while regression models can capture lag and "
        "calendar effects but have very few category-month training examples in this export. "
        "Improve the winner by collecting at least 12–24 complete months, mapping MCCs to product categories, "
        "separating transfers/refunds from discretionary spend, and adding recurring-payment and merchant features.",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest next-month spending forecasts.")
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--report", type=Path, default=Path("ml/FORECAST_REPORT.md"))
    args = parser.parse_args()
    report = markdown_report(run_backtests(load_expenses(args.csv_path)))
    args.report.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
