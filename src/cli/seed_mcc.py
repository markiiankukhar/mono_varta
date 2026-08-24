"""CLI command to populate the mcc_codes table from the Sominemo dataset.

Usage (Docker):
    docker compose exec web flask --app src:create_app seed-mcc

Usage (local):
    uv run flask --app src:create_app seed-mcc

What it does:
    1. Reads data/mcc-loc.json (the Sominemo MCC-Localize-Dataset).
    2. For each MCC code, determines which report category it belongs to
       using the CATEGORY_RANGES mapping.
    3. Upserts all rows into the mcc_codes table (idempotent — safe to re-run).
"""

import json
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext

from src.database import db
from src.models.mcc import Mcc

# ─── Report category ranges ─────────────────────────────────────────────────
# Maps our 12 internal report categories to MCC code ranges (inclusive).
# Any MCC that doesn't fall into these ranges → "Інше".
CATEGORY_RANGES: dict[str, list[tuple[int, int]]] = {
    "Продукти": [
        (5411, 5411),  # Продукти
        (5422, 5422),  # М'ясо
        (5441, 5441),  # Кондитерські
        (5451, 5451),  # Молочні продукти
        (5462, 5462),  # Пекарні
        (5499, 5499),  # Продуктові магазини
    ],
    "Ресторани та кафе": [
        (5812, 5814),  # Кафе, ресторани, бари, фаст-фуд
    ],
    "Транспорт": [
        (4011, 4011),  # Залізниця
        (4111, 4131),  # Перевезення, автобуси
        (4121, 4121),  # Таксі
        (4214, 4214),  # Вантажоперевезення
        (4411, 4411),  # Круїзи
        (4511, 4511),  # Авіалінії
        (4789, 4789),  # Транспорт (інше)
        (5541, 5542),  # АЗС
        (7511, 7523),  # Оренда авто, паркінг
    ],
    "Комунальні послуги": [
        (4900, 4900),  # Комунальні
    ],
    "Одяг та взуття": [
        (5611, 5699),  # Одяг: чоловічий, жіночий, дитячий, аксесуари, взуття
    ],
    "Здоров'я": [
        (5912, 5912),  # Аптеки
        (8011, 8099),  # Медицина, стоматологія, оптика
    ],
    "Розваги": [
        (5735, 5735),  # Музичні інструменти
        (5815, 5818),  # Цифрові товари, ігри
        (7832, 7841),  # Кінотеатри
        (7911, 7999),  # Розваги, спорт, парки
    ],
    "Підписки": [
        (4899, 4899),  # Телебачення, кабельні
    ],
    "Освіта": [
        (8211, 8299),  # Школи, коледжі, університети
    ],
    "Краса та догляд": [
        (7230, 7230),  # Перукарні
        (7297, 7298),  # SPA, масаж, салони
    ],
    "Товари для дому": [
        (5200, 5261),  # Будівельні, садові, скобяні
        (5712, 5719),  # Меблі, текстиль
        (5722, 5722),  # Побутова техніка
    ],
    "Інше": [],  # Fallback — no ranges, catches everything else.
}


def _classify_mcc(code: int) -> str:
    """Return the report category for a given MCC code.

    Iterates CATEGORY_RANGES, returns the first matching category.
    If no range matches → "Інше".
    """
    for category, ranges in CATEGORY_RANGES.items():
        for start, end in ranges:
            if start <= code <= end:
                return category
    return "Інше"


@click.command("seed-mcc")
@with_appcontext
def seed_mcc_command():
    """Populate mcc_codes table from data/mcc-loc.json."""
    # 1. Locate the dataset file.
    data_file = Path(current_app.root_path).parent / "data" / "mcc-loc.json"
    if not data_file.exists():
        click.echo(f"❌ Dataset not found: {data_file}")
        raise SystemExit(1)

    # 2. Load JSON.
    with open(data_file, encoding="utf-8") as f:
        dataset = json.load(f)

    click.echo(f"📦 Loaded {len(dataset)} MCC codes from dataset.")

    # 3. Upsert each code.
    count = 0
    for code_str, translations in dataset.items():
        code = int(code_str)
        description = translations.get("uk", translations.get("ru", "—"))
        category = _classify_mcc(code)

        existing = db.session.get(Mcc, code)
        if existing:
            existing.description = description
            existing.category = category
        else:
            db.session.add(Mcc(code=code, description=description, category=category))
        count += 1

    # 4. Commit all at once.
    db.session.commit()
    click.echo(f"✅ Upserted {count} MCC codes into mcc_codes table.")

    # 5. Print category distribution.
    from sqlalchemy import func

    stats = (
        db.session.query(Mcc.category, func.count(Mcc.code))
        .group_by(Mcc.category)
        .order_by(func.count(Mcc.code).desc())
        .all()
    )
    click.echo("\n📊 Category distribution:")
    for cat, cnt in stats:
        click.echo(f"   {cat:<25} {cnt:>4}")
