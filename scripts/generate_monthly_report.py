#!/usr/bin/env python3
"""
Monthly financial PDF report — mocked data.

Layout: 6 controlled sheets, each an explicit page.
    1. Огляд місяця   — KPI, показники місяця, структура витрат
    2. Транзакції     — найдорожчі транзакції місяця
    3. Порівняння     — категорії проти середнього за пів року (один графік)
    4. Ритм витрат    — календар витрат і щоденна динаміка
    5. Темп і банки   — накопичувальна крива, банки, динаміка заощаджень
    6. ML-аналітика   — прогноз на місяць, виявлені аномалії та підписки

Usage:
    uv run python scripts/generate_monthly_report.py

Output:
    reports/monthly_report_mock.pdf
"""

import calendar
import sys
from pathlib import Path

import numpy as np
from jinja2 import Environment
from weasyprint import CSS, HTML

sys.path.insert(0, str(Path(__file__).parent))

import report_theme as T  # noqa: E402

YEAR = 2026
MONTH = 7
MONTH_NAME = "Липень 2026"


# ─── Mock data ───────────────────────────────────────────────────────────────
def build_mock_data():
    rng = np.random.default_rng(2026)
    days_in_month = calendar.monthrange(YEAR, MONTH)[1]

    # `prev` — минулий місяць (для накопичувальної кривої),
    # `avg6` — середнє за останні пів року (база для порівняння категорій).
    categories = [
        {"name": "Продукти", "amount": 12850_00, "count": 42, "prev": 11200_00, "avg6": 11950_00},
        {"name": "Ресторани та кафе", "amount": 8430_00, "count": 18, "prev": 5900_00, "avg6": 6100_00},
        {"name": "Одяг та взуття", "amount": 6700_00, "count": 3, "prev": 3200_00, "avg6": 3500_00},
        {"name": "Комунальні послуги", "amount": 4850_00, "count": 5, "prev": 4900_00, "avg6": 5000_00},
        {"name": "Транспорт", "amount": 4720_00, "count": 28, "prev": 4500_00, "avg6": 4600_00},
        {"name": "Розваги", "amount": 3200_00, "count": 8, "prev": 2800_00, "avg6": 2700_00},
        {"name": "Інше", "amount": 2470_00, "count": 12, "prev": 2100_00, "avg6": 2250_00},
        {"name": "Здоров'я", "amount": 2100_00, "count": 4, "prev": 1500_00, "avg6": 1350_00},
        {"name": "Підписки", "amount": 1680_00, "count": 6, "prev": 1680_00, "avg6": 1660_00},
        {"name": "Освіта", "amount": 1500_00, "count": 2, "prev": 0, "avg6": 600_00},
    ]

    total_expenses = sum(c["amount"] for c in categories)
    prev_expenses = sum(c["prev"] for c in categories)
    total_income = 65000_00
    savings = total_income - total_expenses
    savings_rate = round(savings / total_income * 100, 1)
    tx_count = sum(c["count"] for c in categories)

    # Row colours mirror the donut slice order so dots and wedges match.
    for i, c in enumerate(categories):
        c["share"] = round(c["amount"] / total_expenses * 100, 1)
        c["avg"] = int(c["amount"] / c["count"]) if c["count"] else 0
        c["delta6"] = round((c["amount"] - c["avg6"]) / c["avg6"] * 100) if c["avg6"] else None
        c["color"] = T.CATEGORY_COLORS[i % len(T.CATEGORY_COLORS)]

    avg6_total = sum(c["avg6"] for c in categories)
    avg6_delta = round((total_expenses - avg6_total) / avg6_total * 100)

    top3_share = round(sum(c["amount"] for c in categories[:3]) / total_expenses * 100, 1)

    # ── Daily series ──
    income_days = {5: 45000_00, 20: 20000_00}
    daily, balances, day_amounts = [], [], {}
    balance = 52000_00
    for day in range(1, days_in_month + 1):
        weekday = calendar.weekday(YEAR, MONTH, day)
        is_weekend = weekday >= 5
        base = 1750_00 if is_weekend else 1150_00
        amount = int(max(0, rng.normal(base, 380_00)))
        if rng.random() < 0.11:
            amount = 0
        income = income_days.get(day, 0)
        balance += income - amount
        daily.append({"day": day, "amount": amount, "income": income, "is_weekend": is_weekend})
        balances.append(balance)
        day_amounts[day] = amount

    # Scale the generated series so it matches the category total exactly.
    factor = total_expenses / sum(d["amount"] for d in daily)
    for d in daily:
        d["amount"] = int(d["amount"] * factor)
        day_amounts[d["day"]] = d["amount"]

    # 7-day moving average
    moving_avg = []
    for i in range(len(daily)):
        window = [d["amount"] for d in daily[max(0, i - 6) : i + 1]]
        moving_avg.append(int(sum(window) / len(window)))

    # Cumulative current vs previous month
    cum_current, running = [], 0
    for d in daily:
        running += d["amount"]
        cum_current.append(running)
    cum_prev, running = [], 0
    prev_daily_avg = prev_expenses / days_in_month
    for i in range(days_in_month):
        running += int(prev_daily_avg * (0.85 + 0.3 * ((i * 7) % 5) / 5))
        cum_prev.append(running)
    cum_prev = [int(v * prev_expenses / cum_prev[-1]) for v in cum_prev]

    jars = [
        {"title": "Відпустка", "balance": 45000_00, "goal": 80000_00, "delta": 5000_00},
        {"title": "MacBook", "balance": 32000_00, "goal": 55000_00, "delta": 3000_00},
        {"title": "Подушка безпеки", "balance": 28000_00, "goal": 100000_00, "delta": 2000_00},
    ]

    # Records
    quiet_days = [d for d in daily if d["amount"] == 0]
    streak = best = 0
    for d in daily:
        streak = streak + 1 if d["amount"] == 0 else 0
        best = max(best, streak)

    history = [
        {"label": "Лют", "amount": 38200_00},
        {"label": "Бер", "amount": 41500_00},
        {"label": "Кві", "amount": 36800_00},
        {"label": "Тра", "amount": 44100_00},
        {"label": "Чер", "amount": prev_expenses},
        {"label": "Лип", "amount": total_expenses},
    ]
    year_delta = round((total_expenses - history[0]["amount"]) / history[0]["amount"] * 100)

    savings_history = [
        {"label": "Лют", "amount": 9800_00},
        {"label": "Бер", "amount": 6200_00},
        {"label": "Кві", "amount": 11400_00},
        {"label": "Тра", "amount": 4900_00},
        {"label": "Чер", "amount": 8100_00},
        {"label": "Лип", "amount": savings},
    ]

    weekday_days = [d for d in daily if not d["is_weekend"]]
    weekend_days = [d for d in daily if d["is_weekend"]]
    weekday_avg = sum(d["amount"] for d in weekday_days) / len(weekday_days)
    weekend_avg = sum(d["amount"] for d in weekend_days) / len(weekend_days)

    avg_daily = total_expenses / days_in_month

    top_transactions = [
        {"merchant": "Zara", "category": "Одяг та взуття", "date": "12.07", "amount": 4180_00},
        {"merchant": "ЖЕК «Комфорт»", "category": "Комунальні послуги", "date": "03.07", "amount": 2940_00},
        {"merchant": "Сільпо", "category": "Продукти", "date": "26.07", "amount": 1860_00},
        {"merchant": "Медлаб Плюс", "category": "Здоров'я", "date": "17.07", "amount": 1420_00},
        {"merchant": "Rozetka", "category": "Інше", "date": "18.07", "amount": 1200_00},
        {"merchant": "Zara", "category": "Одяг та взуття", "date": "05.07", "amount": 1180_00},
        {"merchant": "Kyiv Food Market", "category": "Ресторани та кафе", "date": "19.07", "amount": 1050_00},
        {"merchant": "Comfy", "category": "Інше", "date": "22.07", "amount": 980_00},
        {"merchant": "Аптека Доброго Дня", "category": "Здоров'я", "date": "09.07", "amount": 940_00},
        {"merchant": "Сільпо", "category": "Продукти", "date": "12.07", "amount": 890_00},
        {"merchant": "Multiplex", "category": "Розваги", "date": "27.07", "amount": 860_00},
        {"merchant": "Glovo", "category": "Ресторани та кафе", "date": "21.07", "amount": 820_00},
        {"merchant": "АТБ", "category": "Продукти", "date": "07.07", "amount": 780_00},
        {"merchant": "Bolt", "category": "Транспорт", "date": "14.07", "amount": 740_00},
        {"merchant": "Prostor", "category": "Інше", "date": "29.07", "amount": 690_00},
        {"merchant": "Novus", "category": "Продукти", "date": "24.07", "amount": 660_00},
        {"merchant": "WOG", "category": "Транспорт", "date": "16.07", "amount": 640_00},
        {"merchant": "Booking.com", "category": "Розваги", "date": "30.07", "amount": 620_00},
        {"merchant": "Kyiv Food Market", "category": "Ресторани та кафе", "date": "23.07", "amount": 580_00},
        {"merchant": "EVA", "category": "Інше", "date": "11.07", "amount": 540_00},
    ]
    top_tx_total = sum(t["amount"] for t in top_transactions)

    # ── ML Analytics: Forecasting, Anomalies, Subscriptions ──
    forecast_months = ["Сер", "Вер", "Жов", "Лис", "Гру", "Січ", "Лют", "Бер", "Кві", "Тра", "Чер", "Лип"]
    forecast_actuals = [
        36400_00, 39200_00, 42100_00, 40800_00, 48300_00, 35700_00,
        38200_00, 41500_00, 36800_00, 44100_00, prev_expenses, total_expenses,
    ]
    forecast_amount = 47850_00
    forecast_delta = round((forecast_amount - total_expenses) / total_expenses * 100)

    anomalies = [
        {"merchant": "Zara", "category": "Одяг та взуття", "date": "12.07", "amount": 4180_00, "reason": "Сума чеку вища на 210% від звичної в категорії"},
        {"merchant": "Медлаб Плюс", "category": "Здоров'я", "date": "17.07", "amount": 1420_00, "reason": "Рідкісний продавець із нетипово високим чеком"},
        {"merchant": "Kyiv Food Market", "category": "Ресторани та кафе", "date": "19.07", "amount": 1050_00, "reason": "Чек у ресторані в 2.4 рази перевищує медіану"},
        {"merchant": "Comfy", "category": "Інше", "date": "22.07", "amount": 980_00, "reason": "Незвичний час операції та підвищена сума для категорії"},
        {"merchant": "WOG", "category": "Транспорт", "date": "16.07", "amount": 640_00, "reason": "Повторна заправка протягом одного дня"},
        {"merchant": "Booking.com", "category": "Розваги", "date": "30.07", "amount": 620_00, "reason": "Транскордонна операція в нетиповий день тижня"},
        {"merchant": "Multiplex", "category": "Розваги", "date": "27.07", "amount": 860_00, "reason": "Сума витрат на квитки суттєво перевищує середній рівень"},
        {"merchant": "Сільпо", "category": "Продукти", "date": "26.07", "amount": 1860_00, "reason": "Аномальний чек продуктового кошика (в 3 рази вище норми)"},
        {"merchant": "Rozetka", "category": "Інше", "date": "18.07", "amount": 1200_00, "reason": "Відхилення від типового цінового діапазону замовлень"},
        {"merchant": "Glovo", "category": "Ресторани та кафе", "date": "21.07", "amount": 820_00, "reason": "Нічна доставка з чеком, вищим за 95-й процентиль"},
    ]

    subscriptions = [
        {"merchant": "Netflix", "category": "Підписки", "cadence": "Щомісячно", "amount": 399_00, "status": "Активна"},
        {"merchant": "Spotify", "category": "Підписки", "cadence": "Щомісячно", "amount": 219_00, "status": "Активна"},
        {"merchant": "YouTube Premium", "category": "Підписки", "cadence": "Щомісячно", "amount": 149_00, "status": "Активна"},
        {"merchant": "iCloud 2TB", "category": "Підписки", "cadence": "Щомісячно", "amount": 379_00, "status": "Активна"},
        {"merchant": "ChatGPT Plus", "category": "Підписки", "cadence": "Щомісячно", "amount": 820_00, "status": "Активна"},
        {"merchant": "GitHub Copilot", "category": "Підписки", "cadence": "Щомісячно", "amount": 410_00, "status": "Активна"},
    ]
    subscriptions_total = sum(s["amount"] for s in subscriptions)

    return {
        "user_name": "Олександр Петренко",
        "masked_pan": "•• 4829",
        "month_name": MONTH_NAME,
        "days_in_month": days_in_month,
        "total_income": total_income,
        "total_expenses": total_expenses,
        "prev_expenses": prev_expenses,
        "expenses_delta": round((total_expenses - prev_expenses) / prev_expenses * 100),
        "savings": savings,
        "savings_rate": savings_rate,
        "balance": balances[-1],
        "categories": categories,
        "max_share": max(c["share"] for c in categories),
        "top3_share": top3_share,
        "top_category": categories[0],
        "daily": daily,
        "moving_avg": moving_avg,
        "day_amounts": day_amounts,
        "cum_current": cum_current,
        "cum_prev": cum_prev,
        "jars": jars,
        "jars_total": sum(j["delta"] for j in jars),
        "tx_count": tx_count,
        "avg_ticket": int(total_expenses / tx_count),
        "unique_merchants": 68,
        "new_merchants": 11,
        "cashback": 1245_00,
        "commissions": 87_00,
        "quiet_days_count": len(quiet_days),
        "quiet_days": len(quiet_days),
        "quiet_streak": best,
        "max_quiet_streak": best,
        "weekday_avg": weekday_avg,
        "weekend_avg": weekend_avg,
        "weekend_ratio": round(weekend_avg / weekday_avg, 1),
        "avg_daily": int(avg_daily),
        "top_transactions": top_transactions,
        "top_tx_total": top_tx_total,
        "top_tx_share": round(top_tx_total / total_expenses * 100),
        "history": history,
        "history_len": len(history),
        "year_delta": year_delta,
        "savings_history": savings_history,
        "avg6_total": avg6_total,
        "avg6_delta": avg6_delta,
        "forecast_months": forecast_months,
        "forecast_actuals": forecast_actuals,
        "forecast_amount": forecast_amount,
        "forecast_delta": forecast_delta,
        "anomalies": anomalies,
        "subscriptions": subscriptions,
        "subscriptions_total": subscriptions_total,
    }


# ─── Template ────────────────────────────────────────────────────────────────
TEMPLATE = """<!DOCTYPE html>
<html lang="uk">
<head><meta charset="UTF-8"></head>
<body>

<!-- ══════════════════ 1 — ОГЛЯД ══════════════════ -->
<section class="sheet">

    <div class="masthead">
        <div class="kicker">Mono Varta · Місячний огляд</div>
        <h1>{{ month_name }}</h1>
        <div class="meta">{{ user_name }} &nbsp;·&nbsp; Картка {{ masked_pan }} &nbsp;·&nbsp; {{ days_in_month }} днів</div>
    </div>

    <div class="kpi-row">
        <div class="kpi">
            <div class="cap">Дохід</div>
            <div class="box"><div class="num pos">₴{{ total_income|money }}</div>
            <div class="sub">2 надходження</div></div>
        </div>
        <div class="kpi">
            <div class="cap">Витрати</div>
            <div class="box"><div class="num neg">₴{{ total_expenses|money }}</div>
            <div class="sub">{{ expenses_delta }}% до минулого місяця</div></div>
        </div>
        <div class="kpi">
            <div class="cap">Заощаджено</div>
            <div class="box"><div class="num">₴{{ savings|money }}</div>
            <div class="sub">{{ savings_rate }}% від доходу</div></div>
        </div>
        <div class="kpi">
            <div class="cap">Баланс</div>
            <div class="box"><div class="num">₴{{ balance|money }}</div>
            <div class="sub">на кінець місяця</div></div>
        </div>
    </div>

    <div class="block">
        <div class="band">Показники місяця</div>
        <div class="panel">
            <div class="stat-row">
                <div class="stat">
                    <div class="cap">Витрата на день</div>
                    <div class="val">₴{{ avg_daily|money }}</div>
                    <div class="hint">{{ tx_count }} транзакцій, середній чек ₴{{ avg_ticket|money }}</div>
                </div>
                <div class="stat">
    <div class="cap">Дні без витрат</div>
    <div class="val">{{ quiet_days }}</div>
    <div class="hint">найдовша серія — {{ max_quiet_streak }} {{ max_quiet_streak|days }}</div>
</div>
                <div class="stat">
                    <div class="cap">Вихідні / будні</div>
                    <div class="val">×{{ weekend_ratio }}</div>
                    <div class="hint">₴{{ weekend_avg|money }} проти ₴{{ weekday_avg|money }}</div>
                </div>
            </div>
            <div class="stat-row" style="margin-top:9px; margin-bottom:0;">
                <div class="stat">
                    <div class="cap">Продавці</div>
                    <div class="val">{{ unique_merchants }}</div>
                    <div class="hint">з них {{ new_merchants }} нових</div>
                </div>
                <div class="stat">
                    <div class="cap">Кешбек</div>
                    <div class="val pos">+₴{{ cashback|money }}</div>
                    <div class="hint">комісії −₴{{ commissions|money }}</div>
                </div>
                <div class="stat">
                    <div class="cap">Зміни за цей рік</div>
                    <div class="val">{{ '+' if year_delta > 0 else '' }}{{ year_delta }}%</div>
                    <div class="hint">витрати проти початку року</div>
                </div>
            </div>
        </div>
    </div>

    <div class="block">
        <div class="band">Структура витрат</div>
        <div class="panel">
            <div class="cols">
                <div class="col col-40">
                    <div class="chart"><img src="data:image/png;base64,{{ donut }}"></div>
                    <div class="list" style="margin-top:6px;">
                        <div class="row">
                            <div class="k">Найбільша категорія</div>
                            <div class="v">{{ top_category.name }}</div>
                        </div>
                        <div class="row">
                            <div class="k">Топ-3 категорії</div>
                            <div class="v">{{ top3_share }}%</div>
                        </div>
                        <div class="row">
                            <div class="k">Категорій · транзакцій</div>
                            <div class="v">{{ categories|length }} · {{ tx_count }}</div>
                        </div>
                    </div>
                </div>
                <div class="col col-60">
                    <table class="cat">
                        <colgroup>
                            <col style="width:44%"><col style="width:22%"><col style="width:34%">
                        </colgroup>
                        <thead>
                            <tr>
                                <th>Категорія</th>
                                <th class="num">Сума</th>
                                <th>Частка</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for c in categories %}
                            <tr{{ ' class=alt'|safe if loop.index0 is odd }}>
                                <td>
                                    <div class="cat-name"><span class="dot" style="background:{{ c.color }};"></span>{{ c.name }}</div>
                                    <div class="cat-sub">{{ c.count }} тр. · сер. ₴{{ c.avg|money }}</div>
                                </td>
                                <td class="num">₴{{ c.amount|money }}</td>
                                <td>
                                    <div class="share">
                                        <div class="track"><i style="width:{{ (c.share / max_share * 100)|round|int }}%; background:{{ c.color }};"></i></div>
                                        <div class="pct">{{ c.share }}%</div>
                                    </div>
                                </td>
                            </tr>
                            {% endfor %}
                            <tr class="total">
                                <td>Разом за місяць</td>
                                <td class="num">₴{{ total_expenses|money }}</td>
                                <td>
                                    <div class="share">
                                        <div class="track" style="background:transparent;"></div>
                                        <div class="pct">100%</div>
                                    </div>
                                </td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>

</section>

<!-- ══════════════════ 2 — ТРАНЗАКЦІЇ ══════════════════ -->
<section class="sheet">
    <div class="sheet-head">
        <div class="brand">Найдорожчі транзакції</div>
        <div class="where">{{ month_name }}</div>
    </div>

    <div class="block flow">
        <div class="band">Найдорожчі транзакції місяця</div>
        <div class="panel">
            <table>
                <colgroup>
                    <col style="width:7%"><col style="width:33%">
                    <col style="width:29%"><col style="width:13%"><col style="width:18%">
                </colgroup>
                <thead>
                    <tr>
                        <th>№</th>
                        <th>Продавець</th>
                        <th>Категорія</th>
                        <th>Дата</th>
                        <th class="num">Сума</th>
                    </tr>
                </thead>
                <tbody>
                    {% for t in top_transactions %}
                    <tr>
                        <td class="muted">{{ loop.index }}</td>
                        <td><strong>{{ t.merchant }}</strong></td>
                        <td class="muted">{{ t.category }}</td>
                        <td class="muted">{{ t.date }}</td>
                        <td class="num neg">−₴{{ t.amount|money }}</td>
                    </tr>
                    {% endfor %}
                    <tr class="total">
                        <td></td>
                        <td>Разом топ-{{ top_transactions|length }}</td>
                        <td class="muted">{{ top_tx_share }}% витрат місяця</td>
                        <td></td>
                        <td class="num">₴{{ top_tx_total|money }}</td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>

</section>

<!-- ══════════════════ 3 — ПОРІВНЯННЯ З НОРМОЮ ══════════════════ -->
<section class="sheet">
    <div class="sheet-head">
        <div class="brand">Порівняння з середнім за пів року</div>
        <div class="where">{{ month_name }}</div>
    </div>

    <div class="block">
        <div class="band">Категорії в порівнянні з середнім за останні пів року</div>
        <div class="panel">
            <div class="chart"><img src="data:image/png;base64,{{ dumbbell_chart }}"></div>
            <div class="legend">
                <span class="swatch" style="background:#FFFFFF; border:1px solid {{ c_slate_light }}; border-radius:4px;"></span>Середнє за пів року
                &nbsp;&nbsp;<span class="swatch" style="background:{{ c_clay }}; border-radius:4px;"></span>Цей місяць — більше за норму
                &nbsp;&nbsp;<span class="swatch" style="background:{{ c_olive }}; border-radius:4px;"></span>Цей місяць — менше за норму
            </div>
            <div class="divider"></div>
            <div class="list">
                <div class="row">
                    <div class="k">Разом за місяць проти середнього ₴{{ avg6_total|money }}</div>
                    <div class="v {{ 'neg' if avg6_delta > 0 else 'pos' }}">₴{{ total_expenses|money }} · {{ '+' if avg6_delta > 0 else '−' }}{{ avg6_delta|abs }}%</div>
                </div>
            </div>
        </div>
    </div>

</section>

<!-- ══════════════════ 4 — РИТМ ВИТРАТ ══════════════════ -->
<section class="sheet">
    <div class="sheet-head">
        <div class="brand">Ритм витрат</div>
        <div class="where">{{ month_name }}</div>
    </div>

    <div class="block">
        <div class="band">Календар витрат</div>
        <div class="panel">
            <div class="chart"><img src="data:image/png;base64,{{ calendar_chart }}"></div>
            <div class="legend">Насиченість кольору відповідає сумі витрат за день</div>
        </div>
    </div>

    <div class="block">
        <div class="band">Витрати по днях</div>
        <div class="panel">
            <div class="chart"><img src="data:image/png;base64,{{ daily_chart }}"></div>
            <div class="legend">
                <span class="swatch" style="background:{{ c_teal700 }};"></span>Будні
                &nbsp;&nbsp;<span class="swatch" style="background:{{ c_teal300 }};"></span>Вихідні
                &nbsp;&nbsp;<span class="swatch" style="background:{{ c_teal900 }};"></span>Ковзне середнє 7 днів
                &nbsp;&nbsp;<span class="swatch" style="background:{{ c_clay }};"></span>Середня за місяць
            </div>
        </div>
    </div>

</section>

<!-- ══════════════════ 5 — ТЕМП І НАКОПИЧЕННЯ ══════════════════ -->
<section class="sheet">
    <div class="sheet-head">
        <div class="brand">Темп витрат і накопичення</div>
        <div class="where">{{ month_name }}</div>
    </div>

    <div class="block">
        <div class="band">Накопичувальні витрати в порівнянні з минулим місяцем</div>
        <div class="panel">
            <div class="chart"><img src="data:image/png;base64,{{ cumulative_chart }}"></div>
            <div class="legend">Наростаюча сума витрат від початку місяця, ₴</div>
        </div>
    </div>

    <div class="block">
        <div class="band">Банки</div>
        <div class="panel">
            {% for j in jars %}
            <div class="jar">
                <div class="top">
                    <div class="name">{{ j.title }}</div>
                    <div class="val">₴{{ j.balance|money }} / ₴{{ j.goal|money }}</div>
                </div>
                <div class="bar tall wide"><i style="width:{{ (j.balance / j.goal * 100)|round|int }}%;"></i></div>
                <div class="foot">
                    <div class="left">{{ (j.balance / j.goal * 100)|round|int }}% зібрано · цього місяця +₴{{ j.delta|money }}</div>
                </div>
            </div>
            {% endfor %}
            <div class="list" style="margin-top:2px;">
                <div class="row"><div class="k">Відкладено в банки за місяць</div><div class="v pos">+₴{{ jars_total|money }}</div></div>
            </div>
        </div>
    </div>

    <div class="block">
        <div class="band light">Динаміка заощаджень</div>
        <div class="panel">
            <div class="chart"><img src="data:image/png;base64,{{ savings_chart }}"></div>
            <div class="legend">Заощадження за останні {{ history_len }} місяців, ₴</div>
        </div>
    </div>

</section>

<!-- ══════════════════ 6 — ML-АНАЛІТИКА ТА ПІДПИСКИ ══════════════════ -->
<section class="sheet sheet-analytics">
    <div class="sheet-head">
        <div class="brand">Розумна аналітика та підписки</div>
        <div class="where">{{ month_name }}</div>
    </div>

    <!-- 1. Прогноз витрат -->
    <div class="block">
        <div class="band">Прогноз витрат на наступний місяць</div>
        <div class="panel">
            <div class="chart"><img src="data:image/png;base64,{{ forecast_chart }}"></div>
            <div class="list">
                <div class="row">
                    <div class="k">Очікувані витрати на наступний місяць</div>
                    <div class="v {{ 'neg' if forecast_delta > 0 else 'pos' }}">₴{{ forecast_amount|money }} · {{ '+' if forecast_delta > 0 else '' }}{{ forecast_delta }}% проти липня</div>
                </div>
            </div>
        </div>
    </div>

    <!-- 2. Топ-10 аномалій -->
    <div class="block">
        <div class="band">Виявлені аномальні витрати (ML Anomaly Detection)</div>
        <div class="panel">
            <table>
                <colgroup>
                    <col style="width:5%"><col style="width:24%"><col style="width:20%">
                    <col style="width:9%"><col style="width:14%"><col style="width:28%">
                </colgroup>
                <thead>
                    <tr>
                        <th>№</th>
                        <th>Продавець</th>
                        <th>Категорія</th>
                        <th>Дата</th>
                        <th class="num">Сума</th>
                        <th>Причина виявлення</th>
                    </tr>
                </thead>
                <tbody>
                    {% for a in anomalies %}
                    <tr>
                        <td class="muted">{{ loop.index }}</td>
                        <td><strong>{{ a.merchant }}</strong></td>
                        <td class="muted">{{ a.category }}</td>
                        <td class="muted">{{ a.date }}</td>
                        <td class="num neg">₴{{ a.amount|money }}</td>
                        <td class="muted">{{ a.reason }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>

    <!-- 3. Підписки та регулярні платежі -->
    <div class="block">
        <div class="band">ПІДПИСКИ ТА РЕГУЛЯРНІ ПЛАТЕЖІ</div>
        <div class="panel">
            <table>
                <colgroup>
                    <col style="width:34%"><col style="width:24%">
                    <col style="width:18%"><col style="width:10%"><col style="width:14%">
                </colgroup>
                <thead>
                    <tr>
                        <th>Сервіс</th>
                        <th>Категорія</th>
                        <th>Періодичність</th>
                        <th>Статус</th>
                        <th class="num">Сума</th>
                    </tr>
                </thead>
                <tbody>
                    {% for s in subscriptions %}
                    <tr>
                        <td><strong>{{ s.merchant }}</strong></td>
                        <td class="muted">{{ s.category }}</td>
                        <td class="muted">{{ s.cadence }}</td>
                        <td class="pos">{{ s.status }}</td>
                        <td class="num">₴{{ s.amount|money }}</td>
                    </tr>
                    {% endfor %}
                    <tr class="total">
                        <td colspan="4">Разом регулярних підписок на місяць</td>
                        <td class="num">₴{{ subscriptions_total|money }}</td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>

</section>

</body>
</html>"""


# ─── Build ───────────────────────────────────────────────────────────────────
def main():
    data = build_mock_data()
    days = [d["day"] for d in data["daily"]]

    charts = {
        "daily_chart": T.chart_daily_bars(
            days,
            [d["amount"] for d in data["daily"]],
            [d["is_weekend"] for d in data["daily"]],
            moving_avg=data["moving_avg"],
            size=(8.6, 2.1),
            label_every=2,
        ),
        "cumulative_chart": T.chart_area(
            days,
            [
                {"label": "Минулий місяць", "values": data["cum_prev"], "color": T.TEAL_300},
                {"label": "Цей місяць", "values": data["cum_current"], "color": T.TEAL_900},
            ],
            size=(8.6, 1.9),
        ),
        "donut": T.chart_donut(data["categories"], "за місяць", size=(4.2, 4.2)),
        "dumbbell_chart": T.chart_category_dumbbell(
            [c["name"] for c in data["categories"]],
            [c["amount"] for c in data["categories"]],
            [c["avg6"] for c in data["categories"]],
            size=(7.2, 10.4),
        ),
        "calendar_chart": T.chart_calendar_heatmap(YEAR, MONTH, data["day_amounts"], size=(6.6, 3.4)),
        "savings_chart": T.chart_sparkline(
            [s["amount"] for s in data["savings_history"]],
            [s["label"] for s in data["savings_history"]],
            size=(8.0, 1.7),
        ),
        "forecast_chart": T.chart_next_month_forecast(
            data["forecast_months"],
            data["forecast_actuals"],
            data["forecast_amount"],
            size=(8.6, 1.85),
        ),
    }

    env = Environment(autoescape=True)
    env.filters["money"] = lambda v: T.money(v)
    env.filters["money2"] = lambda v: T.money(v, 2)
    env.filters["days"] = T.plural_days

    html = env.from_string(TEMPLATE).render(
        c_teal900=T.TEAL_900,
        c_teal700=T.TEAL_700,
        c_teal300=T.TEAL_300,
        c_clay=T.CLAY,
        c_olive=T.OLIVE,
        c_slate_light=T.SLATE_LIGHT,
        **data,
        **charts,
    )

    out_dir = Path("reports")
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "monthly_report_mock.pdf"

    # Stylesheet is passed separately so Jinja autoescaping cannot mangle
    # child selectors such as `.bar > i`.
    document = HTML(string=html).render(stylesheets=[CSS(string=T.base_css("MONO VARTA · МІСЯЧНИЙ ЗВІТ"))])
    document.write_pdf(str(out_path))

    print(f"Готово: {out_path}  ({out_path.stat().st_size / 1024:.0f} KB, сторінок: {len(document.pages)})")


if __name__ == "__main__":
    main()
