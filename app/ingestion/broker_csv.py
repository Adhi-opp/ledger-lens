from __future__ import annotations

import io
from typing import Any

import pandas as pd

from app.domain.enums import InstrumentType
from app.domain.money import to_decimal
from app.domain.time import parse_date, parse_timestamp
from app.domain.validators import normalize_currency, normalize_isin, normalize_side
from app.ingestion.normalizers import cleaned_mapping, get_optional, get_required


def normalize_broker_csv(content: bytes) -> list[dict[str, Any]]:
    frame = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)
    records: list[dict[str, Any]] = []

    for line_number, raw_row in enumerate(frame.to_dict(orient="records"), start=2):
        row = cleaned_mapping(raw_row)
        source_tz = str(get_optional(row, "source_timezone", default="Asia/Kolkata"))
        quantity = to_decimal(get_required(row, "quantity", "qty"), 6)
        price = to_decimal(get_required(row, "execution_price", "price"), 8)
        gross_amount = to_decimal(
            get_optional(row, "gross_amount", "trade_amount", default=quantity * price),
            4,
        )

        symbol = str(get_required(row, "symbol")).strip().upper()
        normalized = {
            "external_tx_id": str(get_required(row, "external_tx_id", "broker_trade_id")).strip(),
            "exchange_order_id": get_optional(row, "exchange_order_id", "order_id"),
            "trade_date": parse_date(get_required(row, "trade_date")),
            "execution_ts": parse_timestamp(
                get_required(row, "execution_timestamp", "execution_ts"),
                source_tz,
            ),
            "settlement_date": parse_date(get_required(row, "settlement_date")),
            "isin": normalize_isin(get_required(row, "isin")),
            "symbol": symbol,
            "instrument_type": InstrumentType.EQ_CASH.value,
            "underlying": symbol,
            "expiry": None,
            "strike": None,
            "lot_size": 1,
            "side": normalize_side(get_required(row, "side", "buy_sell")),
            "quantity": quantity,
            "price": price,
            "gross_amount": gross_amount,
            "currency": normalize_currency(get_required(row, "currency")),
            "counterparty_code": str(get_required(row, "counterparty_code", "broker_code")).strip(),
            "account_id": get_optional(row, "account_id", "client_account"),
            "clearing_member_id": get_optional(row, "clearing_member_id", "clearing_member"),
            "segment": get_optional(row, "segment", default="NSE_CM"),
            "settlement_type": get_optional(row, "settlement_type", default="T+1"),
            "fees": to_decimal(get_optional(row, "fees", default="0"), 4),
            "taxes": to_decimal(get_optional(row, "taxes", default="0"), 4),
            "raw_payload": {**row, "_source_line": line_number},
        }
        records.append(normalized)

    return records
