"""
Shared design system for the Mono Varta monthly PDF report.

Palette: soft teal / aqua editorial style.
Typography: serif display headings + sans body with tabular numerals.
No emoji — section bands, hairlines and tinted tables carry the hierarchy.
"""

import base64
import calendar
import io

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.path import Path as MatplotlibPath

matplotlib.use("Agg")

# ─── Palette ─────────────────────────────────────────────────────────────────
AQUA = "#8FCFD2"  # cover background
AQUA_SOFT = "#B9E0E1"
TEAL_900 = "#2F6F6A"
TEAL_700 = "#4E9E97"
TEAL_500 = "#6FBDB8"
TEAL_300 = "#A8D8D4"
TEAL_100 = "#D7EBE9"
PAPER = "#F7F7F5"
INK = "#2B2B2B"
INK_SOFT = "#4A4F4E"
SLATE = "#6B7472"
SLATE_LIGHT = "#9AA3A1"
LINE = "#E3E6E4"
LINE_SOFT = "#EFF1F0"
CLAY = "#C0705C"  # negative / over-budget accent
OLIVE = "#5A8F6E"  # positive accent

CATEGORY_COLORS = [
    TEAL_900,
    TEAL_700,
    TEAL_500,
    TEAL_300,
    "#8CB8B4",
    "#B7D7D4",
    "#5E8C88",
    "#CDE5E3",
    "#7FA8A4",
    "#E0EFEE",
]

TEAL_CMAP = LinearSegmentedColormap.from_list(
    "teal", ["#F1F7F6", TEAL_100, TEAL_300, TEAL_500, TEAL_700, TEAL_900]
)


# ─── Helpers ─────────────────────────────────────────────────────────────────
def money(cents, decimals=0):
    """Format kopiykas as a grouped UAH string: 12850_00 -> '12 850'."""
    value = (cents or 0) / 100
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\u2009")


def plural_days(n: int) -> str:
    """Ukrainian plural for 'день': 1 день, 2 дні, 5 днів."""
    n = abs(int(n))
    if n % 100 in (11, 12, 13, 14):
        return "днів"
    last = n % 10
    if last == 1:
        return "день"
    if last in (2, 3, 4):
        return "дні"
    return "днів"


def setup_matplotlib():
    # Matplotlib 3.10 on Python 3.14 recursively deep-copies the immutable
    # marker Path while constructing tick labels. Returning the same immutable
    # object is equivalent and keeps the report renderer compatible with the
    # interpreter currently used by this project.
    MatplotlibPath.__deepcopy__ = lambda self, memo: self
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8.5,
            "text.color": INK,
            "axes.labelcolor": SLATE,
            "xtick.color": SLATE,
            "ytick.color": SLATE,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "figure.facecolor": "none",
            "axes.facecolor": "none",
            "savefig.transparent": True,
            "axes.grid": False,
        }
    )


def fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=220, bbox_inches="tight", transparent=True, pad_inches=0.02)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def _hairline_y(ax, values, steps=4):
    """Faint horizontal reference lines instead of a full grid."""
    top = max(values) if values else 0
    if top <= 0:
        return
    for i in range(1, steps + 1):
        ax.axhline(y=top / steps * i, color=LINE, linewidth=0.6, zorder=0)


# ─── Charts ──────────────────────────────────────────────────────────────────
def chart_donut(categories, total_label="Витрати", size=(4.6, 4.6)):
    """categories: [{name, amount}] -> donut with centered total."""
    setup_matplotlib()
    fig, ax = plt.subplots(figsize=size)

    cats = [c for c in categories if c["amount"] > 0]
    sizes = [c["amount"] for c in cats]
    colors = CATEGORY_COLORS[: len(cats)]

    wedges, _, autotexts = ax.pie(
        sizes,
        colors=colors,
        autopct=lambda p: f"{p:.0f}%" if p >= 6 else "",
        startangle=90,
        pctdistance=0.79,
        wedgeprops={"width": 0.30, "edgecolor": "white", "linewidth": 1.6},
    )
    for t in autotexts:
        t.set_fontsize(7.5)
        t.set_color("white")
        t.set_fontweight("bold")

    total = sum(sizes)
    ax.text(0, 0.10, money(total), ha="center", va="center", fontsize=17, color=INK, fontweight="bold")
    ax.text(0, -0.16, total_label.upper(), ha="center", va="center", fontsize=7, color=SLATE_LIGHT)
    ax.set_aspect("equal")
    return fig_to_base64(fig)


def chart_daily_bars(days, amounts, weekend_flags, moving_avg=None, size=(9, 2.9), label_every=1):
    """Daily spending bars, weekends in a lighter tint, optional moving-average line."""
    setup_matplotlib()
    fig, ax = plt.subplots(figsize=size)

    values = [a / 100 for a in amounts]
    colors = [TEAL_300 if wk else TEAL_700 for wk in weekend_flags]
    _hairline_y(ax, values)
    ax.bar(range(len(values)), values, color=colors, width=0.62, zorder=2)

    avg = sum(values) / len(values) if values else 0
    ax.axhline(y=avg, color=CLAY, linestyle=(0, (4, 3)), linewidth=1.1, zorder=3)
    ax.text(
        len(values) - 0.4,
        avg,
        f"  сер. {avg:,.0f}".replace(",", "\u2009"),
        va="center",
        fontsize=7,
        color=CLAY,
    )

    if moving_avg:
        ax.plot(
            range(len(moving_avg)),
            [m / 100 for m in moving_avg],
            color=TEAL_900,
            linewidth=1.8,
            zorder=4,
            solid_capstyle="round",
        )

    ax.set_xticks(range(0, len(values), label_every))
    ax.set_xticklabels([str(days[i]) for i in range(0, len(days), label_every)], fontsize=7)
    ax.set_ylim(0, max(values) * 1.22 if values else 1)
    ax.yaxis.set_visible(False)
    return fig_to_base64(fig)


def chart_area(x, series, size=(8.6, 2.7), y_label=None):
    """series: [{label, values, color}] filled area lines (income vs spending style)."""
    setup_matplotlib()
    fig, ax = plt.subplots(figsize=size)

    all_values = []
    for s in series:
        values = [v / 100 for v in s["values"]]
        all_values += values
        ax.fill_between(x, values, alpha=0.22, color=s["color"], zorder=2)
        ax.plot(x, values, color=s["color"], linewidth=2.0, label=s["label"], zorder=3, solid_capstyle="round")

    _hairline_y(ax, all_values)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left", handlelength=1.4)
    ax.set_ylim(0, max(all_values) * 1.2 if all_values else 1)
    ax.yaxis.set_visible(False)
    if y_label:
        ax.set_xlabel(y_label, fontsize=7.5)
    return fig_to_base64(fig)


def chart_calendar_heatmap(year, month, day_amounts, size=(6.4, 3.6)):
    """Month calendar where each day cell is tinted by spending intensity."""
    setup_matplotlib()
    fig, ax = plt.subplots(figsize=size)

    weeks = calendar.monthcalendar(year, month)
    top = max(day_amounts.values()) if day_amounts else 1
    week_labels = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]

    for col, label in enumerate(week_labels):
        ax.text(col + 0.5, 0.55, label, ha="center", va="center", fontsize=7.5, color=SLATE_LIGHT)

    for row, week in enumerate(weeks):
        for col, day in enumerate(week):
            if day == 0:
                continue
            amount = day_amounts.get(day, 0)
            intensity = (amount / top) if top else 0
            face = TEAL_CMAP(0.08 + intensity * 0.85) if amount > 0 else "#F4F6F5"
            ax.add_patch(
                plt.Rectangle(
                    (col + 0.06, -row - 0.94),
                    0.88,
                    0.88,
                    facecolor=face,
                    edgecolor="white",
                    linewidth=1.4,
                    zorder=2,
                )
            )
            text_color = "white" if intensity > 0.55 else SLATE
            ax.text(col + 0.14, -row - 0.24, str(day), fontsize=6.5, color=text_color, zorder=3)
            if amount > 0:
                ax.text(
                    col + 0.5,
                    -row - 0.62,
                    money(amount),
                    ha="center",
                    fontsize=6.8,
                    color=text_color,
                    fontweight="bold",
                    zorder=3,
                )
            else:
                ax.text(col + 0.5, -row - 0.62, "—", ha="center", fontsize=7, color=SLATE_LIGHT, zorder=3)

    ax.set_xlim(0, 7)
    ax.set_ylim(-len(weeks), 1)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig_to_base64(fig)


def chart_category_dumbbell(labels, current, baseline, size=(7.2, 8.6)):
    """One row per category: baseline dot -> current dot, coloured by direction.

    Reads as a single full-page graphic: absolute levels, the gap against the
    baseline, and the percentage drift are all visible in one pass.
    """
    setup_matplotlib()
    fig, ax = plt.subplots(figsize=size)

    cur = [v / 100 for v in current]
    base = [b / 100 for b in baseline]
    y = np.arange(len(labels))
    top = max(cur + base) if cur else 1

    for i in range(1, 5):
        ax.axvline(top / 4 * i, color=LINE, linewidth=0.6, zorder=0)

    for i in y:
        over = cur[i] >= base[i]
        color = CLAY if over else OLIVE
        ax.plot(
            [base[i], cur[i]],
            [i, i],
            color=color,
            linewidth=2.6,
            alpha=0.45,
            solid_capstyle="round",
            zorder=2,
        )
        ax.scatter([base[i]], [i], s=52, color="white", edgecolor=SLATE_LIGHT, linewidth=1.3, zorder=3)
        ax.scatter([cur[i]], [i], s=72, color=color, zorder=4)

        delta = round((cur[i] - base[i]) / base[i] * 100) if base[i] else None
        text = money(cur[i] * 100)
        if delta is not None:
            text += f"    {'+' if delta > 0 else '−'}{abs(delta)}%"
        ax.text(
            max(cur[i], base[i]) + top * 0.03,
            i,
            text,
            va="center",
            fontsize=8.5,
            color=color,
            fontweight="bold",
        )

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9.5)
    ax.invert_yaxis()
    ax.set_xlim(0, top * 1.34)
    ax.xaxis.set_visible(False)
    ax.tick_params(axis="y", length=0, pad=8)
    return fig_to_base64(fig)


def chart_sparkline(values, labels, size=(4.4, 2.0)):
    """Small trend line with endpoint markers."""
    setup_matplotlib()
    fig, ax = plt.subplots(figsize=size)

    vals = [v / 100 for v in values]
    ax.fill_between(range(len(vals)), vals, alpha=0.18, color=TEAL_500)
    ax.plot(range(len(vals)), vals, color=TEAL_900, linewidth=1.9, marker="o", markersize=3.5)
    for i, v in enumerate(vals):
        ax.text(i, v + max(vals) * 0.08, money(v * 100), ha="center", fontsize=7, color=INK_SOFT)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=7)
    ax.set_ylim(0, max(vals) * 1.3)
    ax.yaxis.set_visible(False)
    return fig_to_base64(fig)


def chart_next_month_forecast(months, actual_amounts, forecast_amount, size=(8.6, 1.85)):
    """Render 12 observed monthly totals and one clearly marked forecast.

    Amounts are kopiykas, matching the report data contract.  Production code
    only needs to supply the same ``months``, ``actual_amounts`` and
    ``forecast_amount`` values from the forecasting service.
    """
    setup_matplotlib()
    fig, ax = plt.subplots(figsize=size)

    labels = list(months) + ["Прогноз"]
    values = [amount / 100 for amount in actual_amounts] + [forecast_amount / 100]
    observed_count = len(actual_amounts)
    colors = [TEAL_700] * observed_count + [CLAY]

    _hairline_y(ax, values)
    bars = ax.bar(range(len(values)), values, color=colors, width=0.64, zorder=2)
    # The hatch remains distinguishable in greyscale printouts as well as by colour.
    bars[-1].set_hatch("//")
    bars[-1].set_edgecolor(INK)
    bars[-1].set_linewidth(0.45)

    forecast_x = len(values) - 1
    ax.annotate(
        "прогноз",
        xy=(forecast_x, values[-1]),
        xytext=(forecast_x, values[-1] + max(values) * 0.12),
        ha="center",
        fontsize=6.8,
        color=CLAY,
        fontweight="bold",
        arrowprops={"arrowstyle": "-", "color": CLAY, "linewidth": 0.8},
    )
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=7.0)
    ax.set_ylim(0, max(values) * 1.28 if values else 1)
    ax.yaxis.set_visible(False)
    ax.tick_params(axis="x", length=0, pad=3)
    return fig_to_base64(fig)


# ─── Base CSS ────────────────────────────────────────────────────────────────
def base_css(footer_label: str) -> str:
    """Shared stylesheet. `footer_label` appears in the bottom-left margin box."""
    return f"""
    @page {{
        size: A4;
        margin: 15mm 13mm 16mm 13mm;
        background: {PAPER};
        @bottom-left {{
            content: "{footer_label}";
            font-family: "DejaVu Sans", sans-serif;
            font-size: 7pt;
            letter-spacing: 0.12em;
            color: {SLATE_LIGHT};
        }}
        @bottom-right {{
            content: counter(page) " / " counter(pages);
            font-family: "DejaVu Sans", sans-serif;
            font-size: 7pt;
            letter-spacing: 0.08em;
            color: {SLATE_LIGHT};
        }}
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    html {{ background: {PAPER}; }}

    body {{
        font-family: "DejaVu Sans", "Helvetica Neue", Arial, sans-serif;
        font-size: 9.5pt;
        line-height: 1.45;
        color: {INK};
        font-variant-numeric: tabular-nums;
    }}

    /* ─── Pagination control ─── */
    .sheet + .sheet {{ break-before: page; }}
    /* .block keeps a section band glued to its panel so bands never orphan */
    .block {{ break-inside: avoid; }}
    .panel, .band, .kpi-row, .chart, .stat-row {{ break-inside: avoid; }}
    .block.flow, .block.flow .panel {{ break-inside: auto; }}
    tr, thead {{ break-inside: avoid; }}
    thead {{ display: table-header-group; }}

    /* ─── Masthead ─── */
    .masthead {{
        background-color: {AQUA};
        background-image: linear-gradient(135deg, {AQUA} 0%, {AQUA_SOFT} 100%);
        border-radius: 4px;
        padding: 22px 26px 18px 26px;
        margin-bottom: 13px;
    }}
    .masthead .kicker {{
        font-size: 7.5pt;
        letter-spacing: 0.24em;
        text-transform: uppercase;
        color: {TEAL_900};
    }}
    .masthead h1 {{
        font-family: "Playfair Display", Georgia, "DejaVu Serif", serif;
        font-size: 24pt;
        font-weight: 700;
        line-height: 1.04;
        letter-spacing: -0.01em;
        color: {INK};
        margin: 5px 0 7px 0;
    }}
    .masthead .meta {{
        font-size: 8.5pt;
        color: {INK_SOFT};
        letter-spacing: 0.04em;
    }}

    /* ─── Running header on continuation sheets ─── */
    .sheet-head {{
        display: flex;
        border-bottom: 1px solid {LINE};
        padding-bottom: 7px;
        margin-bottom: 14px;
    }}
    .sheet-head .brand {{
        flex: 1 1 auto;
        font-family: "Playfair Display", Georgia, "DejaVu Serif", serif;
        font-size: 11pt;
        color: {INK};
    }}
    .sheet-head .where {{
        flex: 0 0 auto;
        font-size: 7.5pt;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        color: {SLATE_LIGHT};
        padding-top: 4px;
    }}

    /* ─── Section bands ─── */
    .band {{
        background: {TEAL_500};
        color: #FFFFFF;
        text-transform: uppercase;
        letter-spacing: 0.2em;
        font-size: 7.5pt;
        font-weight: 700;
        text-align: center;
        padding: 5px 8px;
        border-radius: 3px;
        margin: 0 0 8px 0;
    }}
    .band.light {{ background: {TEAL_100}; color: {TEAL_900}; }}

    /* ─── KPI tiles ─── */
    .kpi-row {{ display: flex; margin-bottom: 12px; }}
    .kpi {{ flex: 1 1 0; padding-right: 8px; }}
    .kpi:last-child {{ padding-right: 0; }}
    .kpi .cap {{
        font-size: 6.8pt;
        letter-spacing: 0.16em;
        text-transform: uppercase;
        color: {SLATE_LIGHT};
        text-align: center;
        margin-bottom: 3px;
    }}
    .kpi .box {{
        background: #FFFFFF;
        border: 1px solid {LINE};
        border-radius: 3px;
        padding: 9px 6px 8px 6px;
        text-align: center;
    }}
    .kpi .num {{ font-size: 14pt; font-weight: 700; letter-spacing: -0.01em; }}
    .kpi .num.pos {{ color: {TEAL_900}; }}
    .kpi .num.neg {{ color: {CLAY}; }}
    .kpi .sub {{ font-size: 6.8pt; color: {SLATE_LIGHT}; margin-top: 2px; letter-spacing: 0.04em; }}

    /* ─── Panels ─── */
    .panel {{
        background: #FFFFFF;
        border: 1px solid {LINE};
        border-radius: 4px;
        padding: 12px 14px 13px 14px;
        margin-bottom: 11px;
    }}
    .cols {{ display: flex; }}
    .col {{ flex: 1 1 0; padding-right: 14px; }}
    .col:last-child {{ padding-right: 0; }}
    .col-40 {{ flex: 0 0 40%; }}
    .col-60 {{ flex: 0 0 60%; }}

    .chart {{ text-align: center; }}
    .chart img {{ width: 100%; height: auto; }}
    .legend {{
        font-size: 7pt;
        color: {SLATE_LIGHT};
        text-align: center;
        letter-spacing: 0.06em;
        margin-top: 4px;
    }}
    .swatch {{
        display: inline-block;
        width: 7px;
        height: 7px;
        border-radius: 1px;
        margin-right: 3px;
    }}

    /* ─── Stat rows ─── */
    .stat-row {{ display: flex; margin-bottom: 8px; }}
    .stat {{ flex: 1 1 0; padding-right: 10px; }}
    .stat:last-child {{ padding-right: 0; }}
    .stat .cap {{
        font-size: 6.6pt;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: {SLATE_LIGHT};
    }}
    .stat .val {{ font-size: 11pt; font-weight: 700; margin-top: 2px; }}
    .stat .hint {{ font-size: 7pt; color: {SLATE}; margin-top: 1px; }}

    /* ─── Tables ─── */
    /* table-layout: fixed is required so that percentage widths inside cells
       (e.g. share bars) resolve against a definite column width. */
    table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
    thead th {{
        font-size: 6.8pt;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: {SLATE};
        font-weight: 700;
        text-align: left;
        padding: 6px 8px;
        border-bottom: 1px solid {LINE};
    }}
    tbody td {{
        font-size: 8.5pt;
        padding: 6px 8px;
        border-bottom: 1px solid {LINE_SOFT};
        overflow-wrap: break-word;
    }}
    td.num, th.num {{ text-align: right; }}
    tbody tr:last-child td {{ border-bottom: none; }}
    tr.total td {{
        background: {TEAL_100};
        font-weight: 700;
        border-bottom: none;
        color: {TEAL_900};
    }}
    .muted {{ color: {SLATE}; }}
    .neg {{ color: {CLAY}; font-weight: 700; }}
    .pos {{ color: {OLIVE}; font-weight: 700; }}

    /* ─── Category breakdown ─── */
    /* Rows carry a colour dot that matches the donut slice, so the chart and
       the table can be read as one object. */
    table.cat tbody td {{ padding: 5px 8px; vertical-align: middle; }}
    table.cat tbody tr.alt td {{ background: #FAFBFB; }}
    table.cat tr.total td {{ padding: 6px 8px; }}
    .dot {{
        display: inline-block;
        width: 7px;
        height: 7px;
        border-radius: 4px;
        margin-right: 6px;
    }}
    .cat-name {{ font-weight: 700; letter-spacing: 0.01em; }}
    .cat-sub {{
        font-size: 6.8pt;
        color: {SLATE_LIGHT};
        letter-spacing: 0.05em;
        margin: 1px 0 0 13px;
    }}
    .share {{ display: flex; }}
    .share .track {{
        flex: 1 1 auto;
        background: {LINE_SOFT};
        border-radius: 2px;
        height: 6px;
        margin-top: 4px;
        overflow: hidden;
    }}
    .share .track i {{ display: block; height: 6px; border-radius: 2px; background: {TEAL_500}; }}
    .share .pct {{
        flex: 0 0 auto;
        width: 12mm;
        text-align: right;
        font-size: 8pt;
        color: {INK_SOFT};
    }}

    /* ─── Section separator ─── */
    .divider {{ border-top: 1px solid {LINE}; margin: 11px 0 9px 0; }}

    /* ─── Share / progress bars ─── */
    /* The track always has a definite width so the fill percentage resolves. */
    .bar {{
        background: {LINE_SOFT};
        border-radius: 2px;
        height: 6px;
        width: 26mm;
        overflow: hidden;
    }}
    .bar > i {{ display: block; height: 6px; border-radius: 2px; background: {TEAL_500}; }}
    .bar.wide {{ width: 100%; }}
    .bar.tall {{ height: 9px; }}
    .bar.tall > i {{ height: 9px; background: {TEAL_700}; }}

    .jar {{ margin-bottom: 11px; }}
    .jar .top {{ display: flex; font-size: 8.5pt; margin-bottom: 4px; }}
    .jar .top .name {{ flex: 1 1 auto; font-weight: 700; }}
    .jar .top .val {{ flex: 0 0 auto; color: {SLATE}; }}
    .jar .foot {{ display: flex; font-size: 7pt; color: {SLATE_LIGHT}; margin-top: 3px; }}
    .jar .foot .left {{ flex: 1 1 auto; }}

    /* ─── Key/value lists ─── */
    .list {{ font-size: 8.5pt; }}
    .list .row {{
        display: flex;
        padding: 5px 0;
        border-bottom: 1px solid {LINE_SOFT};
    }}
    .list .row:last-child {{ border-bottom: none; }}
    .list .row .k {{ flex: 1 1 auto; color: {INK_SOFT}; padding-right: 8px; }}
    .list .row .v {{ flex: 0 0 auto; font-weight: 700; }}

    /* ─── Sheet Analytics (compact layout to fit ML blocks on page 6) ─── */
    .sheet-analytics .sheet-head {{ margin-bottom: 8px; padding-bottom: 5px; }}
    .sheet-analytics .block {{ margin-bottom: 8px; }}
    .sheet-analytics .band {{ margin-bottom: 4px; padding: 3px 6px; font-size: 7.0pt; letter-spacing: 0.16em; }}
    .sheet-analytics .panel {{ padding: 6px 9px; margin-bottom: 0; }}
    .sheet-analytics .divider {{ margin: 3px 0; }}
    .sheet-analytics .legend {{ margin-top: 2px; font-size: 6.4pt; }}
    .sheet-analytics .list .row {{ padding: 3px 0; font-size: 7.6pt; }}
    .sheet-analytics table thead th {{ font-size: 7.0pt; padding: 3.5px 5px; }}
    .sheet-analytics table tbody td {{ font-size: 7.6pt; padding: 3.5px 5px; line-height: 1.35; }}
    """
