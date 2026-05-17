import re
from typing import Any


ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def normalize_isin(value: Any) -> str:
    isin = str(value).strip().upper()
    if not ISIN_RE.fullmatch(isin):
        raise ValueError(f"invalid ISIN: {value}")
    return isin


def normalize_side(value: Any) -> str:
    side = str(value).strip().upper()
    if side not in {"BUY", "SELL"}:
        raise ValueError(f"invalid side: {value}")
    return side


def normalize_currency(value: Any) -> str:
    currency = str(value).strip().upper()
    if len(currency) != 3 or not currency.isalpha():
        raise ValueError(f"invalid currency: {value}")
    return currency
