"""Decimal-safe money helpers — authoritative financial arithmetic must use these."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Optional, Union

MoneyLike = Union[Decimal, int, float, str, None]

TWOPLACES = Decimal("0.01")
ZERO = Decimal("0")


def to_decimal(value: MoneyLike, *, default: Optional[Decimal] = None) -> Decimal:
    """Convert to Decimal. Invalid / missing values do NOT silently become zero unless default is set."""
    if value is None or value == "":
        if default is not None:
            return default
        raise ValueError("missing monetary value")
    if isinstance(value, Decimal):
        return value
    try:
        # Avoid float binary artifacts when possible
        if isinstance(value, float):
            return Decimal(str(value))
        return Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        if default is not None:
            return default
        raise ValueError(f"invalid monetary value: {value!r}") from exc


def money(value: MoneyLike, *, default: Decimal = ZERO) -> Decimal:
    """Lenient converter for aggregation (invalid → default). Prefer to_decimal in strict paths."""
    try:
        return to_decimal(value)
    except ValueError:
        return default


def q2(value: MoneyLike) -> Decimal:
    return money(value).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def as_float(value: MoneyLike) -> float:
    """Bridge to legacy float APIs — prefer keeping Decimal in new code."""
    return float(q2(value))


def sum_money(items, key: str, predicate=None) -> float:
    """Sum a money field across items using Decimal, return float for JSON APIs."""
    total = ZERO
    for item in items or []:
        if predicate is not None and not predicate(item):
            continue
        if not isinstance(item, dict):
            continue
        total += money(item.get(key))
    return as_float(total)


def add_money(*values: MoneyLike) -> float:
    total = ZERO
    for v in values:
        total += money(v)
    return as_float(total)
