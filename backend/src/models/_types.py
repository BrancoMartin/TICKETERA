"""Column helpers shared by the models (data-model.md §1 conventions)."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import Numeric

# NUMERIC(12,2) mapped to Decimal; never float (T016).
MONEY = Numeric(12, 2, asdecimal=True)


def sql_in(column: str, values: Iterable[str]) -> str:
    """Render ``column IN ('a','b')`` for CHECK constraints from trusted constants."""
    rendered = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({rendered})"
