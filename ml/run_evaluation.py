"""Backtesting and evaluation of Anomalies and Subscriptions models for Mono Varta.

Evaluates 3 users across 3 holdout months (May 2026, June 2026, July 2026) using
historical data starting from January 2024.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.anomalies.data import Charge, monthly_totals
from ml.anomalies.detector import (
    Anomaly,
    iqr_outliers,
    isolation_forest,
    ratio_threshold,
    robust_zscore,
)
from ml.anomalies.evaluate import evaluate_flags, reference_anomalies
from ml.subscriptions.data import normalize_merchant
from ml.subscriptions.detector import (
    RecurringPrediction,
    dbscan_predictions,
    heuristic_predictions,
    interval_stat_predictions,
)
from ml.subscriptions.evaluate import evaluate_predictions

# Account mapping for 3 users (based on PostgreSQL database where account.type = 'black')
# User 122: Маркіян Кухар - Account 156 (UAH, Black)
# User 123: Юлія Петрушинська - Accounts 161 (USD, Black), 162 (UAH, Black)
# User 124: Олексій Петрушинський - Accounts 163 (USD, Black), 164 (EUR, Black), 165 (UAH, Black)
USERS_CONFIG = {
    122: {
        "name": "Маркіян Кухар",
        "email": "kuharmarko64@gmail.com",
        "black_accounts": [156],
        "primary_uah_account": 156,
    },
    123: {
        "name": "Юлія Петрушинська",
        "email": "kuhar.julia14@gmail.com",
        "black_accounts": [161, 162],
        "primary_uah_account": 162,
    },
    124: {
        "name": "Олексій Петрушинський",
        "email": "petrushynskyi.oleksii@gmail.com",
        "black_accounts": [163, 164, 165],
        "primary_uah_account": 165,
    },
}

TEST_ITERATIONS = [
    {
        "test_id": 1,
        "name": "Test 1 (May 2026)",
        "target_month": date(2026, 5, 1),
        "history_start": date(2024, 1, 1),
        "history_end": date(2026, 4, 30),
        "holdout_start": date(2026, 5, 1),
        "holdout_end": date(2026, 5, 31),
    },
    {
        "test_id": 2,
        "name": "Test 2 (June 2026)",
        "target_month": date(2026, 6, 1),
        "history_start": date(2024, 1, 1),
        "history_end": date(2026, 5, 31),
        "holdout_start": date(2026, 6, 1),
        "holdout_end": date(2026, 6, 30),
    },
    {
        "test_id": 3,
        "name": "Test 3 (July 2026)",
        "target_month": date(2026, 7, 1),
        "history_start": date(2024, 1, 1),
        "history_end": date(2026, 6, 30),
        "holdout_start": date(2026, 7, 1),
        "holdout_end": date(2026, 7, 31),
    },
]

SUBSCRIPTION_ALGORITHMS = [
    ("6A_rule_heuristic", heuristic_predictions),
    ("6B_interval_statistics", interval_stat_predictions),
    ("6D_dbscan", dbscan_predictions),
]

ANOMALY_ALGORITHMS = [
    ("7A_ratio_threshold", ratio_threshold),
    ("7B_robust_zscore", robust_zscore),
    ("7C_iqr_outlier", iqr_outliers),
    ("7D_isolation_forest", isolation_forest),
]


def load_charges_from_csv(
    csv_path: str | Path,
    account_ids: list[int] | None = None,
    start_date: date | None = date(2024, 1, 1),
) -> list[Charge]:
    """Load negative transactions from CSV matching specified accounts and start date."""
    charges: list[Charge] = []
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        for row in reader:
            try:
                acc_id = int(row["account_id"])
                if account_ids is not None and acc_id not in account_ids:
                    continue
                amount_raw = int(row["amount"])
                if amount_raw >= 0:
                    continue
                occurred_on = datetime.fromisoformat(row["transaction_time"]).date()
                if start_date is not None and occurred_on < start_date:
                    continue
            except (KeyError, TypeError, ValueError):
                continue

            raw_merchant = (
                row.get("merchant_name")
                or row.get("counter_name")
                or row.get("description")
                or ""
            ).strip()
            mcc = (row.get("mcc") or "unknown").strip()
            amount = -amount_raw / 100.0
            charges.append(Charge(occurred_on, amount, raw_merchant, mcc))

    return sorted(charges, key=lambda c: c.occurred_on)


def run_evaluation(csv_path: str | Path) -> dict[str, Any]:
    results: dict[str, Any] = {
        "users": {},
        "subscription_summary": {},
        "anomaly_summary": {},
    }

    for user_id, config in USERS_CONFIG.items():
        user_name = config["name"]
        black_accounts = config["black_accounts"]
        charges = load_charges_from_csv(csv_path, black_accounts, start_date=date(2024, 1, 1))

        user_res: dict[str, Any] = {
            "name": user_name,
            "total_charges": len(charges),
            "accounts": black_accounts,
            "subscription_tests": [],
            "anomaly_tests": [],
            "subscription_predictions_detail": [],
            "anomaly_flags_detail": [],
        }

        for test in TEST_ITERATIONS:
            target = test["target_month"]
            test_name = test["name"]
            history = [c for c in charges if c.occurred_on < target]
            current = [
                c for c in charges if c.occurred_on.year == target.year and c.occurred_on.month == target.month
            ]

            # 1. Subscriptions evaluation
            for alg_name, detector in SUBSCRIPTION_ALGORITHMS:
                preds = detector(history)
                eval_metrics = evaluate_predictions(preds, current)
                row = {
                    "user_id": user_id,
                    "user_name": user_name,
                    "test": test["test_id"],
                    "test_name": test_name,
                    "month": target.strftime("%Y-%m"),
                    "algorithm": alg_name,
                    "history_charges": len(history),
                    "holdout_charges": len(current),
                    **eval_metrics,
                }
                user_res["subscription_tests"].append(row)

                # Store predictions details for qualitative analysis
                for p in preds:
                    # Check if matched in current
                    matched_charges = [
                        c for c in current
                        if c.key == p.key and abs((c.occurred_on - p.next_date).days) <= 40
                    ]
                    user_res["subscription_predictions_detail"].append({
                        "test_id": test["test_id"],
                        "month": target.strftime("%Y-%m"),
                        "algorithm": alg_name,
                        "key": p.key,
                        "cadence": p.cadence,
                        "confidence": round(p.confidence, 3),
                        "predicted_amount": round(p.predicted_amount, 2),
                        "predicted_date": p.next_date.isoformat(),
                        "occurrences_seen": p.occurrences,
                        "is_matched": len(matched_charges) > 0,
                        "matched_actual_amount": round(matched_charges[0].amount, 2) if matched_charges else None,
                        "matched_actual_date": matched_charges[0].occurred_on.isoformat() if matched_charges else None,
                    })

            # 2. Anomalies evaluation
            refs = reference_anomalies(history, current)
            for alg_name, detector in ANOMALY_ALGORITHMS:
                flags = detector(history, current)
                metrics = evaluate_flags(flags, refs)
                metrics["yield"] = len(flags) * 1_000 / max(len(current), 1)
                row = {
                    "user_id": user_id,
                    "user_name": user_name,
                    "test": test["test_id"],
                    "test_name": test_name,
                    "month": target.strftime("%Y-%m"),
                    "algorithm": alg_name,
                    "history_charges": len(history),
                    "holdout_charges": len(current),
                    **metrics,
                }
                user_res["anomaly_tests"].append(row)

                for f in flags:
                    user_res["anomaly_flags_detail"].append({
                        "test_id": test["test_id"],
                        "month": target.strftime("%Y-%m"),
                        "algorithm": alg_name,
                        "scope": f.scope,
                        "category": f.category,
                        "merchant": f.merchant,
                        "occurred_on": f.occurred_on.isoformat(),
                        "amount": round(f.amount, 2),
                        "score": round(f.score, 2),
                        "reason": f.reason,
                    })

        results["users"][user_id] = user_res

    return results


if __name__ == "__main__":
    csv_file = Path("ml/data/transactions.csv")
    res = run_evaluation(csv_file)
    print(f"Evaluation complete for {len(res['users'])} users.")
    with open("ml/reports/evaluation_raw.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("Saved raw results to ml/reports/evaluation_raw.json")
