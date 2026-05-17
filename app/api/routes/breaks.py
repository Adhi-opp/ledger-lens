from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text

from app.db import transaction
from app.domain.enums import BreakFlag, TransactionState
from app.ledger.dlq import list_dlq
from app.ledger.state_machine import list_breaks, resolve_break_override
from app.schemas.breaks import OverrideRequest

router = APIRouter(prefix="/breaks", tags=["breaks"])


@router.get("")
def read_breaks(
    state: TransactionState | None = Query(default=TransactionState.UNRECONCILED),
    flag: BreakFlag | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    rows = list_breaks(state=state, limit=limit)
    if flag is not None:
        rows = [r for r in rows if r["flag"] == flag.value]
    return rows


@router.get("/dlq")
def read_dlq(
    reason: BreakFlag | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    return list_dlq(reason=reason, limit=limit)


@router.get("/{break_id}")
def read_break_detail(break_id: UUID) -> dict:
    """Return a single break with the matched broker + ledger rows side-by-side."""
    with transaction() as conn:
        break_row = conn.execute(
            text("SELECT * FROM reconciliation_breaks WHERE break_id = :id"),
            {"id": break_id},
        ).mappings().first()
        if break_row is None:
            raise HTTPException(status_code=404, detail="break not found")

        broker = None
        ledger = None
        if break_row["broker_execution_id"]:
            broker = conn.execute(
                text(
                    """
                    SELECT broker_execution_id, external_tx_id, trade_date, execution_ts,
                           isin, symbol, instrument_type, underlying, expiry, strike,
                           lot_size, side, quantity, price, gross_amount, currency,
                           counterparty_code, segment, state
                    FROM broker_executions
                    WHERE broker_execution_id = :id
                    """
                ),
                {"id": break_row["broker_execution_id"]},
            ).mappings().first()
        if break_row["ledger_entry_id"]:
            ledger = conn.execute(
                text(
                    """
                    SELECT ledger_entry_id, internal_tx_id, trade_date, booked_ts,
                           isin, symbol, instrument_type, underlying, expiry, strike,
                           lot_size, side, quantity, booked_price, booked_amount,
                           currency, counterparty_code, book, valuation_ts, state
                    FROM internal_ledger_entries
                    WHERE ledger_entry_id = :id
                    """
                ),
                {"id": break_row["ledger_entry_id"]},
            ).mappings().first()

        audit_rows = conn.execute(
            text(
                """
                SELECT audit_id, entity_type, previous_state, new_state, actor,
                       justification, created_at
                FROM audit_log
                WHERE entity_id = :id
                ORDER BY created_at ASC
                """
            ),
            {"id": break_id},
        ).mappings()

        return {
            "break": dict(break_row),
            "broker": dict(broker) if broker else None,
            "ledger": dict(ledger) if ledger else None,
            "audit_trail": [dict(r) for r in audit_rows],
        }


@router.post("/{break_id}/resolve-override")
def override_break_resolution(break_id: UUID, request: OverrideRequest) -> dict:
    try:
        return resolve_break_override(break_id, request.actor, request.justification)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
