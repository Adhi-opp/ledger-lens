from __future__ import annotations

import io
from typing import Any, Optional

import pandas as pd

from app.domain.enums import InstrumentType
from app.domain.money import to_decimal
from app.domain.symbol_parser import SymbolParseError, parse_zerodha_symbol
from app.domain.time import parse_date, parse_timestamp
from app.domain.validators import normalize_isin, normalize_side
from app.ingestion.normalizers import cleaned_mapping, get_optional, get_required


_TRADE_TYPE_TO_SIDE = {"buy": "BUY", "sell": "SELL", "b": "BUY", "s": "SELL"}


def normalize_zerodha_tradebook(
    content: bytes,
    counterparty_code: str = "ZERODHA",
    account_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Normalize a Zerodha tradebook CSV into broker_executions records.

    Zerodha exports lack several institutional fields (counterparty,
    clearing_member, fees, taxes, gross_amount). They are populated with
    defaults that the operator can override at ingest time. The raw row is
    preserved in raw_payload for full traceability.
    """
    frame = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)
    records: list[dict[str, Any]] = []

    for line_number, raw_row in enumerate(frame.to_dict(orient="records"), start=2):
        row = cleaned_mapping(raw_row)

        trade_id = str(get_required(row, "trade_id")).strip()
        order_id = get_optional(row, "order_id")
        exchange = str(get_required(row, "exchange")).strip().upper()
        segment_code = str(get_required(row, "segment")).strip().upper()
        symbol = str(get_required(row, "symbol")).strip().upper()
        expiry_str = get_optional(row, "expiry_date")

        try:
            instrument = parse_zerodha_symbol(
                symbol=symbol,
                exchange=exchange,
                segment=segment_code,
                expiry_date_str=str(expiry_str) if expiry_str else None,
            )
        except SymbolParseError as exc:
            raise ValueError(
                f"line {line_number}: {exc} (trade_id={trade_id})"
            ) from exc

        quantity = to_decimal(get_required(row, "quantity"), 6)
        price = to_decimal(get_required(row, "price"), 8)
        gross_amount = to_decimal(quantity * price, 4)

        trade_type = str(get_required(row, "trade_type")).strip().lower()
        side = _TRADE_TYPE_TO_SIDE.get(trade_type)
        if side is None:
            raise ValueError(
                f"line {line_number}: unknown trade_type '{trade_type}' (trade_id={trade_id})"
            )
        side = normalize_side(side)

        trade_date_value = parse_date(get_required(row, "trade_date"))
        execution_ts = parse_timestamp(
            get_required(row, "order_execution_time"),
            "Asia/Kolkata",
        )

        isin_raw = get_optional(row, "isin")
        isin = normalize_isin(isin_raw) if isin_raw else None
        if instrument.instrument_type == InstrumentType.EQ_CASH and isin is None:
            raise ValueError(
                f"line {line_number}: equity row missing ISIN (trade_id={trade_id})"
            )

        normalized = {
            "external_tx_id": trade_id,
            "exchange_order_id": str(order_id) if order_id else None,
            "trade_date": trade_date_value,
            "execution_ts": execution_ts,
            "settlement_date": trade_date_value,
            "isin": isin,
            "symbol": instrument.raw_symbol,
            "instrument_type": instrument.instrument_type.value,
            "underlying": instrument.underlying,
            "expiry": instrument.expiry,
            "strike": instrument.strike,
            "lot_size": instrument.lot_size,
            "side": side,
            "quantity": quantity,
            "price": price,
            "gross_amount": gross_amount,
            "currency": "INR",
            "counterparty_code": counterparty_code,
            "account_id": account_id,
            "clearing_member_id": None,
            "segment": instrument.segment.value,
            "settlement_type": _settlement_type_for(instrument.segment.value),
            "fees": None,
            "taxes": None,
            "raw_payload": {**row, "_source_line": line_number},
        }
        records.append(normalized)

    return records


def _settlement_type_for(segment: str) -> str:
    if segment.endswith("_FO") or segment.endswith("_COM"):
        return "DAILY_MTM"
    return "T+1"
