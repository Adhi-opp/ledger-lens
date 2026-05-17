from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


def to_decimal(value: Any, scale: int) -> Decimal:
    if value is None or value == "":
        raise ValueError("numeric value is required")
    try:
        parsed = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"invalid numeric value: {value}") from exc

    quantum = Decimal("1").scaleb(-scale)
    return parsed.quantize(quantum, rounding=ROUND_HALF_UP)


def abs_decimal(value: Decimal, scale: int) -> Decimal:
    quantum = Decimal("1").scaleb(-scale)
    return abs(value).quantize(quantum, rounding=ROUND_HALF_UP)
