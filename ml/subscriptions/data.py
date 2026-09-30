"""Subscription-oriented transaction loading and merchant normalisation."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass(frozen=True)
class Charge:
    occurred_on: date
    amount: float
    merchant: str
    mcc: str

    @property
    def key(self) -> str:
        """Stable merchant key, with MCC plus a rounded amount as fallback."""
        normalized = normalize_merchant(self.merchant)
        return f"merchant:{normalized}" if normalized else f"mcc:{self.mcc}:amount:{round(self.amount / 10) * 10:.0f}"


def normalize_merchant(value: str) -> str:
    """Collapse casing, card/order numbers, and punctuation in merchant names."""
    value = value.casefold()
    value = re.sub(r"\d+", " ", value)
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def load_charges(
    csv_path: str | Path,
    account_ids: list[int] | None = None,
    start_date: date | None = None,
) -> list[Charge]:
    """Load outgoing transactions from the Monobank export in UAH."""
    charges: list[Charge] = []
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            try:
                if account_ids is not None:
                    raw_acc = row.get("account_id")
                    if raw_acc is None or int(raw_acc) not in account_ids:
                        continue
                amount = int(row["amount"])
                occurred_on = datetime.fromisoformat(row["transaction_time"]).date()
                if start_date is not None and occurred_on < start_date:
                    continue
            except (KeyError, TypeError, ValueError):
                continue
            if amount >= 0:
                continue
            merchant = (row.get("merchant_name") or row.get("counter_name") or row.get("description") or "").strip()
            charges.append(Charge(occurred_on, -amount / 100, merchant, (row.get("mcc") or "unknown").strip()))
    if not charges:
        raise ValueError("No outgoing transactions found in CSV.")
    return sorted(charges, key=lambda charge: charge.occurred_on)
