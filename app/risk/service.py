from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from uuid import UUID, uuid4

import pandas as pd
from sqlalchemy import bindparam, text

from app.config import get_settings
from app.db import transaction
from app.risk.concentration import concentration_breaches
from app.risk.exposure import build_exposure_frame
from app.risk.var import historical_var


@dataclass(frozen=True)
class RiskRunResult:
    risk_result_id: UUID
    exposure_count: int
    alert_count: int
    historical_var: Decimal
    portfolio_value: Decimal


def run_risk(
    capital_base: Decimal,
    as_of_ts: datetime | None = None,
    window_days: int = 30,
    confidence_level: float = 0.99,
) -> RiskRunResult:
    settings = get_settings()
    as_of = as_of_ts or datetime.now(timezone.utc)
    risk_result_id = uuid4()
    capital_base_float = float(capital_base)

    with transaction() as conn:
        positions = pd.DataFrame(_fetch_reconciled_positions(conn, as_of))
        if positions.empty:
            raise ValueError("no reconciled ledger positions with market prices were found")

        exposures = build_exposure_frame(positions, capital_base_float)
        symbol_exposures = exposures.groupby("symbol", as_index=False)["exposure_amount"].sum()
        price_history = pd.DataFrame(
            _fetch_price_history(conn, list(symbol_exposures["symbol"]), as_of, window_days)
        )
        var_value = historical_var(price_history, symbol_exposures, confidence_level)
        portfolio_value = float(exposures["exposure_amount"].sum())
        alerts = concentration_breaches(exposures, settings.concentration_limit_pct)

        conn.execute(
            text(
                """
                INSERT INTO risk_results (
                  risk_result_id, as_of_ts, window_days, confidence_level,
                  historical_var, portfolio_value, result_payload
                )
                VALUES (
                  :risk_result_id, :as_of_ts, :window_days, :confidence_level,
                  :historical_var, :portfolio_value, CAST(:result_payload AS jsonb)
                )
                """
            ),
            {
                "risk_result_id": risk_result_id,
                "as_of_ts": as_of,
                "window_days": window_days,
                "confidence_level": Decimal(str(confidence_level)).quantize(Decimal("0.0001")),
                "historical_var": _money(var_value),
                "portfolio_value": _money(portfolio_value),
                "result_payload": json.dumps(
                    {
                        "capital_base": str(capital_base),
                        "symbols": list(symbol_exposures["symbol"]),
                        "method": "historical_var",
                    },
                    separators=(",", ":"),
                ),
            },
        )

        for row in exposures.to_dict(orient="records"):
            conn.execute(
                text(
                    """
                    INSERT INTO portfolio_exposures (
                      exposure_id, as_of_ts, symbol, isin, counterparty_code,
                      net_quantity, market_price, exposure_amount, capital_base, exposure_pct
                    )
                    VALUES (
                      :exposure_id, :as_of_ts, :symbol, :isin, :counterparty_code,
                      :net_quantity, :market_price, :exposure_amount, :capital_base,
                      :exposure_pct
                    )
                    """
                ),
                {
                    "exposure_id": uuid4(),
                    "as_of_ts": as_of,
                    "symbol": row["symbol"],
                    "isin": row["isin"],
                    "counterparty_code": row["counterparty_code"],
                    "net_quantity": _quantity(row["net_quantity"]),
                    "market_price": _price(row["market_price"]),
                    "exposure_amount": _money(row["exposure_amount"]),
                    "capital_base": _money(capital_base_float),
                    "exposure_pct": _ratio(row["exposure_pct"]),
                },
            )

        for alert in alerts:
            conn.execute(
                text(
                    """
                    INSERT INTO concentration_alerts (
                      alert_id, risk_result_id, as_of_ts, dimension, dimension_value,
                      exposure_pct, limit_pct
                    )
                    VALUES (
                      :alert_id, :risk_result_id, :as_of_ts, :dimension, :dimension_value,
                      :exposure_pct, :limit_pct
                    )
                    """
                ),
                {
                    "alert_id": uuid4(),
                    "risk_result_id": risk_result_id,
                    "as_of_ts": as_of,
                    "dimension": alert["dimension"],
                    "dimension_value": alert["dimension_value"],
                    "exposure_pct": _ratio(alert["exposure_pct"]),
                    "limit_pct": _ratio(alert["limit_pct"]),
                },
            )

    return RiskRunResult(
        risk_result_id=risk_result_id,
        exposure_count=len(exposures),
        alert_count=len(alerts),
        historical_var=_money(var_value),
        portfolio_value=_money(portfolio_value),
    )


def _fetch_reconciled_positions(conn: Any, as_of_ts: datetime) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """
            WITH latest_prices AS (
              SELECT DISTINCT ON (symbol, isin)
                symbol, isin, close_price, price_ts
              FROM market_prices
              WHERE price_ts <= :as_of_ts
              ORDER BY symbol, isin, price_ts DESC
            )
            SELECT
              l.ledger_entry_id, l.symbol, l.isin, l.side, l.quantity,
              l.counterparty_code, p.close_price AS market_price
            FROM internal_ledger_entries l
            JOIN reconciliation_matches m ON m.ledger_entry_id = l.ledger_entry_id
            JOIN latest_prices p ON p.symbol = l.symbol AND p.isin = l.isin
            WHERE l.state = 'RECONCILED'
            """
        ),
        {"as_of_ts": as_of_ts},
    ).mappings()
    return [dict(row) for row in rows]


def _fetch_price_history(
    conn: Any,
    symbols: list[str],
    as_of_ts: datetime,
    window_days: int,
) -> list[dict[str, Any]]:
    if not symbols:
        return []
    statement = text(
        """
        SELECT symbol, isin, trade_date, close_price
        FROM market_prices
        WHERE symbol IN :symbols
          AND price_ts <= :as_of_ts
          AND trade_date >= (
            CAST(:as_of_ts AS date) - (:window_days * interval '1 day')
          )::date
        ORDER BY trade_date ASC
        """
    ).bindparams(bindparam("symbols", expanding=True))
    rows = conn.execute(
        statement,
        {"symbols": tuple(symbols), "as_of_ts": as_of_ts, "window_days": window_days},
    ).mappings()
    return [dict(row) for row in rows]


def _money(value: float | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _price(value: float | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)


def _quantity(value: float | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def _ratio(value: float | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
