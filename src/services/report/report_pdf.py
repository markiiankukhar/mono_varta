"""PDF generation service for monthly reports.

Takes the aggregated data dict (from ReportDataService) and renders it
into a 6-page PDF using WeasyPrint + Jinja2 + matplotlib charts.
"""

from jinja2 import Environment
from weasyprint import CSS, HTML

from src.services.report import report_theme as T


class ReportPdfService:
    """Renders a monthly report PDF from aggregated data.

    Usage:
        service = ReportPdfService()
        pdf_bytes = service.generate(data)
        # pdf_bytes is ready to upload to MinIO or attach to email.
    """

    def generate(self, data: dict) -> bytes:
        """Render the full monthly report as a PDF."""
        # 1. Будуємо графіки у форматі Base64
        charts = self._build_charts(data)

        # 2. Налаштування Jinja2 Environment та реєстрація кастомних фільтрів
        env = Environment(autoescape=True)
        env.filters["money"] = lambda v: T.money(v)
        env.filters["money2"] = lambda v: T.money(v, 2)
        env.filters["days"] = T.plural_days

        # 3. Передача кольорів
        colors = {
            "c_teal900": T.TEAL_900,
            "c_teal700": T.TEAL_700,
            "c_teal300": T.TEAL_300,
            "c_clay": T.CLAY,
            "c_olive": T.OLIVE,
            "c_slate_light": T.SLATE_LIGHT,
        }

        # Отримуємо списки з data
        categories = data.get("categories") or []
        savings_history = data.get("savings_history") or []

        # Формуємо топову категорію, якщо вона відсутня або None
        top_cat = data.get("top_category")
        if not top_cat:
            top_cat = categories[0] if categories else {"name": "—", "amount": 0, "share": 0}

        # Обчислюємо допоміжні змінні з безпечними дефолтними значеннями
        max_share = max((c.get("share", 0) for c in categories), default=1) or 1
        quiet_streak = data.get("max_quiet_streak") or data.get("quiet_streak") or 0
        quiet_days = data.get("quiet_days") or data.get("quiet_days_count") or 0

        # Повний словник контексту з фолбеками для всіх ключових полів
        context = {
            **data,
            **charts,
            **colors,
            "top_category": top_cat,
            "top3_share": data.get("top3_share", 0),
            "max_share": max_share,
            "max_quiet_streak": quiet_streak,
            "quiet_days": quiet_days,
            "year_delta": data.get("year_delta", 0),
            "top_tx_share": data.get("top_tx_share", 0),
            "top_tx_total": data.get("top_tx_total", 0),
            "avg6_total": data.get("avg6_total", 0),
            "avg6_delta": data.get("avg6_delta", 0),
            "jars_total": data.get("jars_total", 0),
            "history_len": len(savings_history),
            "forecast_amount": data.get("forecast_amount", 0),
            "forecast_delta": data.get("forecast_delta", 0),
            "anomalies": data.get("anomalies") or [],
            "subscriptions": data.get("subscriptions") or [],
            "subscriptions_total": data.get("subscriptions_total")
            or sum(s.get("amount", 0) for s in (data.get("subscriptions") or [])),
        }

        html = env.from_string(TEMPLATE).render(**context)

        # 4. Формуємо футер та створюємо документ WeasyPrint
        month_name = data.get("month_name", "")
        footer_label = (
            f"MONO VARTA · МІСЯЧНИЙ ЗВІТ · {month_name}"
            if month_name
            else "MONO VARTA · МІСЯЧНИЙ ЗВІТ"
        )

        document = HTML(string=html).render(
            stylesheets=[CSS(string=T.base_css(footer_label))]
        )

        # 5. Повертаємо raw bytes PDF
        return document.write_pdf()

    def _build_charts(self, data: dict) -> dict[str, str]:
        """Generate all chart images as base64-encoded PNGs."""
        daily_data = data.get("daily", [])
        days = [d["day"] for d in daily_data]
        days_count = len(days)

        # 1. Кумулятивний графік (cumulative_chart)
        cum_series = []

        # Минулий місяць (якщо є)
        cum_prev = data.get("cum_prev", [])
        if cum_prev and days_count > 0:
            if len(cum_prev) < days_count:
                cum_prev = cum_prev + [cum_prev[-1]] * (days_count - len(cum_prev))
            else:
                cum_prev = cum_prev[:days_count]

            cum_series.append({
                "label": "Минулий місяць",
                "values": cum_prev,
                "color": T.TEAL_300,
            })

        # Цей місяць (якщо є)
        cum_curr = data.get("cum_curr", data.get("cum_current", []))
        if cum_curr and days_count > 0:
            cum_series.append({
                "label": "Цей місяць",
                "values": cum_curr[:days_count],
                "color": T.TEAL_900,
            })

        # Фолбек: якщо серії порожні, передаємо нулі
        if not cum_series:
            cum_series.append({
                "label": "Цей місяць",
                "values": [0] * max(days_count, 1),
                "color": T.TEAL_900,
            })

        # 2. Графік заощаджень (savings_chart)
        savings_history = data.get("savings_history", [])
        if savings_history:
            savings_vals = [s["amount"] for s in savings_history]
            savings_labels = [s["label"] for s in savings_history]
        else:
            savings_vals = [0]
            savings_labels = [data.get("month_name", "Липень")]

        # 3. Формування словника всіх потрібних графіків
        charts = {
            "donut": T.chart_donut(
                data.get("categories", []),
                "за місяць",
            ),
            "daily_chart": T.chart_daily_bars(
                days,
                [d["amount"] for d in daily_data],
                [d["is_weekend"] for d in daily_data],
                moving_avg=data.get("moving_avg"),
                size=(8.6, 2.1),
                label_every=2,
            ),
            "cumulative_chart": T.chart_area(
                days if days else [1],
                cum_series,
                size=(8.6, 1.9),
            ),
            "calendar_chart": T.chart_calendar_heatmap(
                data.get("year", 2026),
                data.get("month", 7),
                data.get("day_amounts", {}),
            ),
            "savings_chart": T.chart_sparkline(
                savings_vals,
                savings_labels,
                size=(8.0, 1.7),
            ),
            "forecast_chart": T.chart_next_month_forecast(
                data.get("forecast_months", []),
                data.get("forecast_actuals", []),
                data.get("forecast_amount", 0),
                size=(8.6, 1.85),
            ),
        }

        # 4. Графік-гантель (dumbbell_chart) — за наявності базової лінії
        categories = data.get("categories", [])
        if categories and "avg6" in categories[0]:
            charts["dumbbell_chart"] = T.chart_category_dumbbell(
                [c["name"] for c in categories],
                [c["amount"] for c in categories],
                [c["avg6"] for c in categories],
                size=(7.2, 10.4),
            )

        return charts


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
                    <div class="v {{ 'neg' if forecast_delta > 0 else 'pos' }}">₴{{ forecast_amount|money }} · {{ '+' if forecast_delta > 0 else '' }}{{ forecast_delta }}% проти поточного місяця</div>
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
                    {% else %}
                    <tr>
                        <td colspan="6" class="muted" style="text-align:center;">Аномальних витрат у цьому місяці не виявлено</td>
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
                    {% else %}
                    <tr>
                        <td colspan="5" class="muted" style="text-align:center;">Регулярних підписок у цьому місяці не виявлено</td>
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
