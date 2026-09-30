import numpy as np
from sklearn.cluster import DBSCAN
from src.models.transaction import Transaction


def detect_subscriptions(expenses: list[tuple[Transaction, str, str]]) -> list[dict]:
    """Виявляє регулярні підписки за допомогою кластеризації щільності (6D DBSCAN)."""
    if not expenses:
        return []

    # Відсікаємо категорії, які забруднюють видачу хибними спрацьовуваннями
    exclude_cats = {"Перекази", "Продукти", "Готівка", "Транспорт"}

    merchants_data = {}
    for tx, cat, mcc_desc in expenses:
        if cat in exclude_cats:
            continue
        merchant = getattr(tx, "merchant_name", None) or getattr(tx, "description", None) or mcc_desc or "Невідомо"
        if merchant not in merchants_data:
            merchants_data[merchant] = []
        merchants_data[merchant].append((tx, cat))

    subscriptions = []
    for merchant, tx_list in merchants_data.items():
        if len(tx_list) < 2:
            continue

        # Кластеризація за сумою (допуск коливань курсу) та днем місяця
        X = np.array([[tx.transaction_time.day, abs(tx.amount) / 1000] for tx, _ in tx_list])

        # eps=3.0 (допуск 3 дні зсуву), min_samples=2
        dbscan = DBSCAN(eps=3.0, min_samples=2)
        labels = dbscan.fit_predict(X)

        if any(label != -1 for label in labels):
            last_tx, cat_name = tx_list[-1]
            subscriptions.append({
                "merchant": merchant,
                "category": cat_name,
                "cadence": "Щомісячно",
                "status": "Активна",
                "amount": abs(last_tx.amount)
            })

    unique_subs = {s["merchant"]: s for s in subscriptions}.values()
    return sorted(unique_subs, key=lambda x: x["amount"], reverse=True)