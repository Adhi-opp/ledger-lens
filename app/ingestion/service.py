from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import text

from app.db import transaction
from app.ingestion.broker_csv import normalize_broker_csv
from app.ingestion.market_prices import normalize_market_prices_csv
from app.ingestion.subledger_json import normalize_subledger_json
from app.ingestion.zerodha_tradebook import normalize_zerodha_tradebook


@dataclass(frozen=True)
class IngestionResult:
    batch_id: UUID
    row_count: int
    source_type: str
    file_checksum: str


_BROKER_INSERT_SQL = text(
    """
    INSERT INTO broker_executions (
      broker_execution_id, batch_id, external_tx_id, exchange_order_id,
      trade_date, execution_ts, settlement_date, isin, symbol,
      instrument_type, underlying, expiry, strike, lot_size,
      side, quantity, price, gross_amount, currency, counterparty_code,
      account_id, clearing_member_id, segment, settlement_type,
      fees, taxes, raw_payload
    )
    VALUES (
      :broker_execution_id, :batch_id, :external_tx_id, :exchange_order_id,
      :trade_date, :execution_ts, :settlement_date, :isin, :symbol,
      CAST(:instrument_type AS instrument_type), :underlying, :expiry, :strike, :lot_size,
      :side, :quantity, :price, :gross_amount, :currency, :counterparty_code,
      :account_id, :clearing_member_id, :segment, :settlement_type,
      :fees, :taxes, CAST(:raw_payload AS jsonb)
    )
    """
)


def ingest_broker_csv(content: bytes, file_name: str, source_name: str) -> IngestionResult:
    rows = normalize_broker_csv(content)
    checksum = hashlib.sha256(content).hexdigest()
    batch_id = uuid4()

    with transaction() as conn:
        _insert_batch(
            conn,
            batch_id,
            source_name,
            "BROKER_EXECUTION_CSV",
            file_name,
            checksum,
            len(rows),
        )
        for row in rows:
            conn.execute(
                _BROKER_INSERT_SQL,
                {
                    **row,
                    "broker_execution_id": uuid4(),
                    "batch_id": batch_id,
                    "raw_payload": _to_json(row["raw_payload"]),
                },
            )

    return IngestionResult(batch_id, len(rows), "BROKER_EXECUTION_CSV", checksum)


def ingest_zerodha_tradebook(
    content: bytes,
    file_name: str,
    source_name: str,
    counterparty_code: str = "ZERODHA",
    account_id: Optional[str] = None,
) -> IngestionResult:
    """Ingest a Zerodha tradebook CSV into broker_executions.

    Same target table as the institutional broker CSV path, but the Zerodha
    normalizer handles the column-set differences (no ISIN on derivatives, no
    counterparty in source, no fees/taxes/gross_amount) and parses the
    tradingsymbol into instrument_type/underlying/expiry/strike/lot_size.
    """
    rows = normalize_zerodha_tradebook(
        content,
        counterparty_code=counterparty_code,
        account_id=account_id,
    )
    checksum = hashlib.sha256(content).hexdigest()
    batch_id = uuid4()

    with transaction() as conn:
        _insert_batch(
            conn,
            batch_id,
            source_name,
            "ZERODHA_TRADEBOOK_CSV",
            file_name,
            checksum,
            len(rows),
        )
        for row in rows:
            conn.execute(
                _BROKER_INSERT_SQL,
                {
                    **row,
                    "broker_execution_id": uuid4(),
                    "batch_id": batch_id,
                    "raw_payload": _to_json(row["raw_payload"]),
                },
            )

    return IngestionResult(batch_id, len(rows), "ZERODHA_TRADEBOOK_CSV", checksum)


def ingest_subledger_json(content: bytes, file_name: str, source_name: str) -> IngestionResult:
    rows = normalize_subledger_json(content)
    checksum = hashlib.sha256(content).hexdigest()
    batch_id = uuid4()

    with transaction() as conn:
        _insert_batch(
            conn,
            batch_id,
            source_name,
            "INTERNAL_LEDGER_JSON",
            file_name,
            checksum,
            len(rows),
        )
        for row in rows:
            conn.execute(
                text(
                    """
                    INSERT INTO internal_ledger_entries (
                      ledger_entry_id, batch_id, internal_tx_id, trade_date, booked_ts,
                      isin, symbol, instrument_type, underlying, expiry, strike, lot_size,
                      side, quantity, booked_price, booked_amount,
                      currency, counterparty_code, account_id, book, valuation_ts, raw_payload
                    )
                    VALUES (
                      :ledger_entry_id, :batch_id, :internal_tx_id, :trade_date, :booked_ts,
                      :isin, :symbol, CAST(:instrument_type AS instrument_type),
                      :underlying, :expiry, :strike, :lot_size,
                      :side, :quantity, :booked_price, :booked_amount,
                      :currency, :counterparty_code, :account_id, :book, :valuation_ts,
                      CAST(:raw_payload AS jsonb)
                    )
                    """
                ),
                {
                    **row,
                    "ledger_entry_id": uuid4(),
                    "batch_id": batch_id,
                    "raw_payload": _to_json(row["raw_payload"]),
                },
            )

    return IngestionResult(batch_id, len(rows), "INTERNAL_LEDGER_JSON", checksum)


def ingest_market_prices_csv(content: bytes, file_name: str, source_name: str) -> IngestionResult:
    rows = normalize_market_prices_csv(content)
    checksum = hashlib.sha256(content).hexdigest()
    batch_id = uuid4()

    with transaction() as conn:
        _insert_batch(
            conn,
            batch_id,
            source_name,
            "MARKET_PRICES_CSV",
            file_name,
            checksum,
            len(rows),
        )
        for row in rows:
            conn.execute(
                text(
                    """
                    INSERT INTO market_prices (
                      market_price_id, batch_id, price_ts, trade_date, isin, symbol,
                      close_price, currency, source_name, raw_payload
                    )
                    VALUES (
                      :market_price_id, :batch_id, :price_ts, :trade_date, :isin, :symbol,
                      :close_price, :currency, :source_name, CAST(:raw_payload AS jsonb)
                    )
                    ON CONFLICT (source_name, trade_date, isin, symbol)
                    DO UPDATE SET
                      price_ts = EXCLUDED.price_ts,
                      close_price = EXCLUDED.close_price,
                      raw_payload = EXCLUDED.raw_payload
                    """
                ),
                {
                    **row,
                    "market_price_id": uuid4(),
                    "batch_id": batch_id,
                    "raw_payload": _to_json(row["raw_payload"]),
                },
            )

    return IngestionResult(batch_id, len(rows), "MARKET_PRICES_CSV", checksum)


def _insert_batch(
    conn: Any,
    batch_id: UUID,
    source_name: str,
    source_type: str,
    file_name: str,
    checksum: str,
    row_count: int,
) -> None:
    conn.execute(
        text(
            """
            INSERT INTO ingestion_batches (
              batch_id, source_name, source_type, file_name, file_checksum, row_count, status
            )
            VALUES (
              :batch_id, :source_name, :source_type, :file_name, :file_checksum, :row_count,
              'RECEIVED'
            )
            """
        ),
        {
            "batch_id": batch_id,
            "source_name": source_name,
            "source_type": source_type,
            "file_name": file_name,
            "file_checksum": checksum,
            "row_count": row_count,
        },
    )


def _to_json(value: Any) -> str:
    return json.dumps(value, default=str, separators=(",", ":"))
