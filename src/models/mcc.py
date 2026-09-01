"""MCC (Merchant Category Code) model.

Stores the mapping of 4-digit MCC codes to Ukrainian descriptions and
our internal spending categories (for report grouping).

Source dataset: https://github.com/Sominemo/MCC-Localize-Dataset
Population: flask seed-mcc (see src/cli/seed_mcc.py)
"""

from src.database import db


class Mcc(db.Model):
    """A single MCC entry with its Ukrainian description and report category.

    Columns:
        code        — 4-digit MCC (e.g. 5411). Primary key.
        description — Ukrainian description from Sominemo dataset (e.g. "Продукти").
        category    — Our internal report category (e.g. "Продукти", "Транспорт").
                      Populated by matching code ranges in CATEGORY_RANGES.
    """

    __tablename__ = "mcc_codes"

    code = db.Column(db.Integer, primary_key=True, autoincrement=False)
    description = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(100), nullable=False, default="Інше", index=True)

    def __repr__(self):
        return f"<Mcc {self.code}: {self.category}>"
