from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

import pandas as pd

from app.domain.enums import MatchPass
from app.domain.money import abs_decimal
from app.reconciliation.match_models import MatchCandidate


def deterministic_exact_match(
    broker_frame: pd.DataFrame,
    ledger_frame: pd.DataFrame,
) -> list[MatchCandidate]:
    if broker_frame.empty or ledger_frame.empty:
        return []

    broker = broker_frame.copy()
    ledger = ledger_frame.copy()
    broker["tx_key"] = broker["external_tx_id"]
    ledger["tx_key"] = ledger["internal_tx_id"]
    broker["amount_key"] = broker["gross_amount"].map(lambda value: str(abs_decimal(value, 4)))
    ledger["amount_key"] = ledger["booked_amount"].map(lambda value: str(abs_decimal(value, 4)))
    broker["quantity_key"] = broker["quantity"].map(lambda value: str(abs_decimal(value, 6)))
    ledger["quantity_key"] = ledger["quantity"].map(lambda value: str(abs_decimal(value, 6)))

    merged = broker.merge(
        ledger,
        on=["tx_key", "symbol", "side", "quantity_key", "amount_key", "currency"],
        suffixes=("_broker", "_ledger"),
    )

    return _select_one_to_one_matches(merged, MatchPass.PASS_1_EXACT)


def time_price_fuzzy_match(
    broker_frame: pd.DataFrame,
    ledger_frame: pd.DataFrame,
    already_matched_brokers: set,
    already_matched_ledgers: set,
    time_window_seconds: int,
    price_tolerance_pct: float,
) -> list[MatchCandidate]:
    if broker_frame.empty or ledger_frame.empty:
        return []

    broker = broker_frame[~broker_frame["broker_execution_id"].isin(already_matched_brokers)].copy()
    ledger = ledger_frame[~ledger_frame["ledger_entry_id"].isin(already_matched_ledgers)].copy()
    if broker.empty or ledger.empty:
        return []

    broker["quantity_key"] = broker["quantity"].map(lambda value: str(abs_decimal(value, 6)))
    ledger["quantity_key"] = ledger["quantity"].map(lambda value: str(abs_decimal(value, 6)))

    merged = broker.merge(
        ledger,
        on=[
            "trade_date",
            "symbol",
            "side",
            "quantity_key",
            "currency",
            "counterparty_code",
        ],
        suffixes=("_broker", "_ledger"),
    )
    if merged.empty:
        return []

    merged["time_delta_ms"] = merged.apply(
        lambda row: int(
            abs(row["execution_ts"] - row["booked_ts"]).total_seconds() * 1000
        ),
        axis=1,
    )
    merged["price_delta_pct"] = merged.apply(
        lambda row: _decimal_ratio_abs(row["price"], row["booked_price"]),
        axis=1,
    )
    merged["price_delta_bps"] = merged["price_delta_pct"].map(
        lambda value: (value * Decimal("10000")).quantize(Decimal("0.000001"))
    )
    merged["amount_delta"] = merged.apply(
        lambda row: (row["gross_amount"] - row["booked_amount"]).quantize(Decimal("0.0001")),
        axis=1,
    )
    merged["same_tx_id"] = merged["external_tx_id"] == merged["internal_tx_id"]
    merged = merged[
        (merged["time_delta_ms"] <= time_window_seconds * 1000)
        & (merged["price_delta_pct"] <= Decimal(str(price_tolerance_pct)))
    ]
    if merged.empty:
        return []

    merged["match_score"] = merged.apply(
        lambda row: (
            0 if row["same_tx_id"] else 1,
            row["time_delta_ms"],
            row["price_delta_bps"],
            abs(row["amount_delta"]),
        ),
        axis=1,
    )
    merged = merged.sort_values("match_score")
    return _select_one_to_one_matches(merged, MatchPass.PASS_2_TIME_PRICE_FUZZY)


def _select_one_to_one_matches(frame: pd.DataFrame, match_pass: MatchPass) -> list[MatchCandidate]:
    matches: list[MatchCandidate] = []
    used_brokers: set = set()
    used_ledgers: set = set()

    for row in frame.to_dict(orient="records"):
        broker_id = row["broker_execution_id"]
        ledger_id = row["ledger_entry_id"]
        if broker_id in used_brokers or ledger_id in used_ledgers:
            continue
        used_brokers.add(broker_id)
        used_ledgers.add(ledger_id)
        matches.append(
            MatchCandidate(
                broker_execution_id=broker_id,
                ledger_entry_id=ledger_id,
                match_pass=match_pass,
                time_delta_ms=row.get("time_delta_ms"),
                price_delta_bps=row.get("price_delta_bps"),
                amount_delta=row.get("amount_delta"),
            )
        )

    return matches


def _decimal_ratio_abs(left: Decimal, right: Decimal) -> Decimal:
    if right == 0:
        return Decimal("Infinity")
    return (abs(left - right) / right).quantize(Decimal("0.0000000001"), rounding=ROUND_HALF_UP)
