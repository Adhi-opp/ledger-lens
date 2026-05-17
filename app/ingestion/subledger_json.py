from __future__ import annotations

import json
from typing import Any

from app.domain.enums import InstrumentType
from app.domain.money import to_decimal
from app.domain.time import parse_date, parse_timestamp
from app.domain.validators import normalize_currency, normalize_isin, normalize_side
from app.ingestion.normalizers import cleaned_mapping, get_optional, get_required


def normalize_subledger_json(content: bytes) -> list[dict[str, Any]]:
    payload = json.loads(content.decode("utf-8"))
    rows = payload.get("ledger_entries", payload) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("internal ledger JSON must be a list or contain ledger_entries")

    records: list[dict[str, Any]] = []
    for index, raw_row in enumerate(rows):
        row = cleaned_mapping(raw_row)
        source_tz = str(get_optional(row, "source_timezone", default="Asia/Kolkata"))
        quantity = to_decimal(get_required(row, "quantity", "qty"), 6)
        booked_price = to_decimal(get_required(row, "booked_price", "price"), 8)
        booked_amount = to_decimal(
            get_optional(row, "booked_amount", "gross_amount", default=quantity * booked_price),
            4,
        )

        valuation_raw = get_optional(row, "valuation_timestamp", "valuation_ts")
        isin_raw = get_optional(row, "isin")
        instrument_type_raw = str(
            get_optional(row, "instrument_type", default=InstrumentType.EQ_CASH.value)
        ).upper()
        expiry_raw = get_optional(row, "expiry", "expiry_date")
        strike_raw = get_optional(row, "strike")
        symbol = str(get_required(row, "symbol")).strip().upper()
        normalized = {
            "internal_tx_id": str(get_required(row, "internal_tx_id", "transaction_id")).strip(),
            "trade_date": parse_date(get_required(row, "trade_date")),
            "booked_ts": parse_timestamp(
                get_required(row, "booked_timestamp", "booked_ts"),
                source_tz,
            ),
            "isin": normalize_isin(isin_raw) if isin_raw else None,
            "symbol": symbol,
            "instrument_type": instrument_type_raw,
            "underlying": str(get_optional(row, "underlying", default=symbol)).upper(),
            "expiry": parse_date(expiry_raw) if expiry_raw else None,
            "strike": to_decimal(strike_raw, 8) if strike_raw else None,
            "lot_size": int(get_optional(row, "lot_size", default=1)),
            "side": normalize_side(get_required(row, "side", "buy_sell")),
            "quantity": quantity,
            "booked_price": booked_price,
            "booked_amount": booked_amount,
            "currency": normalize_currency(get_required(row, "currency")),
            "counterparty_code": str(get_required(row, "counterparty_code")).strip(),
            "account_id": get_optional(row, "account_id", "client_account"),
            "book": get_optional(row, "book", default="EQUITY_CASH"),
            "valuation_ts": parse_timestamp(valuation_raw, source_tz) if valuation_raw else None,
            "raw_payload": {**row, "_source_index": index},
        }
        records.append(normalized)

    return records
