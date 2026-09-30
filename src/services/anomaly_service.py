import numpy as np
from src.models.transaction import Transaction

def detect_anomalies(expenses: list[tuple[Transaction, str, str]]) -> list[dict]:
    """Виявляє аномальні витрати (викиди) за допомогою методу 7C IQR Outlier."""
    if not expenses:
        return []

    # Групуємо витрати за категоріями
    categories_data = {}
    for tx, cat, mcc_desc in expenses:
        if cat not in categories_data:
            categories_data[cat] = []
        categories_data[cat].append((tx, cat, mcc_desc))

    anomalies = []
    for cat_name, tx_list in categories_data.items():
        if len(tx_list) < 4:
            continue  # Потрібно мінімум 4 транзакції для коректного IQR

        amounts = [abs(t[0].amount) for t in tx_list]
        q1 = np.percentile(amounts, 25)
        q3 = np.percentile(amounts, 75)
        iqr = q3 - q1
        upper_fence = q3 + 1.5 * iqr

        for tx, _, mcc_desc in tx_list:
            amount = abs(tx.amount)
            # Фільтруємо викиди та відсікаємо мікротранзакції (< 500 UAH)
            if amount > upper_fence and amount > 500_00:
                merchant = getattr(tx, "merchant_name", None) or getattr(tx, "description", None) or mcc_desc or "Невідомо"
                anomalies.append({
                    "merchant": merchant,
                    "category": cat_name,
                    "date": tx.transaction_time.strftime("%d.%m"),
                    "amount": amount,
                    "reason": f"Сума чеку значно вища за типову в категорії"
                })

    # Повертаємо топ-10 найбільших аномалій
    return sorted(anomalies, key=lambda x: x["amount"], reverse=True)[:10]