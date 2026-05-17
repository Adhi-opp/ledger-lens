from __future__ import annotations

import io
from typing import Any

import pandas as pd

from app.domain.money import to_decimal
from app.domain.time import parse_date, parse_timestamp
from app.domain.validators import normalize_currency, normalize_isin
from app.ingestion.normalizers import cleaned_mapping, get_optional, get_required


def normalize_market_prices_csv(content: bytes) -> list[dict[str, Any]]:
    frame = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)
    records: list[dict[str, Any]] = []

    for line_number, raw_row in enumerate(frame.to_dict(orient="records"), start=2):
        row = cleaned_mapping(raw_row)
        source_tz = str(get_optional(row, "source_timezone", default="Asia/Kolkata"))
        price_ts = parse_timestamp(get_required(row, "price_timestamp", "price_ts"), source_tz)
        records.append(
            {
                "price_ts": price_ts,
                "trade_date": parse_date(get_required(row, "trade_date")),
                "isin": normalize_isin(get_required(row, "isin")),
                "symbol": str(get_required(row, "symbol")).strip().upper(),
                "close_price": to_decimal(get_required(row, "close_price", "close"), 8),
                "currency": normalize_currency(get_required(row, "currency")),
                "source_name": str(get_required(row, "source_name")).strip(),
                "raw_payload": {**row, "_source_line": line_number},
            }
        )

    return records
