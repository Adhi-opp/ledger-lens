from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from app.domain.enums import BreakFlag
from app.reconciliation.match_models import BreakCandidate


def build_break_candidates(
    unmatched_brokers: list[dict[str, Any]],
    unmatched_ledgers: list[dict[str, Any]],
    stale_valuation_hours: int,
) -> list[BreakCandidate]:
    candidates: list[BreakCandidate] = []
    remaining_ledgers = {row["ledger_entry_id"]: row for row in unmatched_ledgers}

    for broker in unmatched_brokers:
        ledger = _find_same_transaction_candidate(broker, remaining_ledgers.values())
        if ledger:
            remaining_ledgers.pop(ledger["ledger_entry_id"])
            candidates.append(
                BreakCandidate(
                    flag=BreakFlag.PRICE_MISMATCH,
                    severity="HIGH",
                    broker_execution_id=broker["broker_execution_id"],
                    ledger_entry_id=ledger["ledger_entry_id"],
                    details={
                        "reason": "transaction_id_and_isin_match_but_amount_or_price_failed",
                        "external_tx_id": broker["external_tx_id"],
                        "internal_tx_id": ledger["internal_tx_id"],
                        "isin": broker["isin"],
                        "broker_price": str(broker["price"]),
                        "ledger_price": str(ledger["booked_price"]),
                        "broker_amount": str(broker["gross_amount"]),
                        "ledger_amount": str(ledger["booked_amount"]),
                        "amount_delta": str(
                            Decimal(broker["gross_amount"]) - Decimal(ledger["booked_amount"])
                        ),
                    },
                )
            )
            continue

        candidates.append(
            BreakCandidate(
                flag=BreakFlag.ORPHAN_TX,
                severity="HIGH",
                broker_execution_id=broker["broker_execution_id"],
                ledger_entry_id=None,
                details={
                    "reason": "broker_execution_has_no_matching_internal_ledger_entry",
                    "external_tx_id": broker["external_tx_id"],
                    "isin": broker["isin"],
                    "symbol": broker["symbol"],
                    "execution_ts": broker["execution_ts"].isoformat(),
                },
            )
        )

    for ledger in remaining_ledgers.values():
        flag = (
            BreakFlag.STALE_VALUATION
            if _is_stale_valuation(ledger.get("valuation_ts"), stale_valuation_hours)
            else BreakFlag.ORPHAN_TX
        )
        candidates.append(
            BreakCandidate(
                flag=flag,
                severity="MEDIUM" if flag == BreakFlag.STALE_VALUATION else "HIGH",
                broker_execution_id=None,
                ledger_entry_id=ledger["ledger_entry_id"],
                details={
                    "reason": (
                        "ledger_entry_valuation_is_missing_or_stale"
                        if flag == BreakFlag.STALE_VALUATION
                        else "internal_ledger_entry_has_no_matching_broker_execution"
                    ),
                    "internal_tx_id": ledger["internal_tx_id"],
                    "isin": ledger["isin"],
                    "symbol": ledger["symbol"],
                    "booked_ts": ledger["booked_ts"].isoformat(),
                    "valuation_ts": (
                        ledger["valuation_ts"].isoformat() if ledger.get("valuation_ts") else None
                    ),
                },
            )
        )

    return candidates


def _find_same_transaction_candidate(
    broker: dict[str, Any],
    ledgers: Any,
) -> dict[str, Any] | None:
    for ledger in ledgers:
        if (
            broker["external_tx_id"] == ledger["internal_tx_id"]
            and broker["isin"] == ledger["isin"]
            and broker["side"] == ledger["side"]
        ):
            return ledger
    return None


def _is_stale_valuation(value: datetime | None, stale_valuation_hours: int) -> bool:
    if value is None:
        return True
    now = datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    age_seconds = (now - value).total_seconds()
    return age_seconds > stale_valuation_hours * 3600
