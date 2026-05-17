from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pandas as pd
from sqlalchemy import text

from app.config import get_settings
from app.db import transaction
from app.domain.enums import MatchPass, TransactionState
from app.reconciliation.match_models import BreakCandidate, MatchCandidate
from app.reconciliation.passes import deterministic_exact_match, time_price_fuzzy_match
from app.reconciliation.rules import build_break_candidates


@dataclass(frozen=True)
class ReconciliationResult:
    run_id: UUID
    exact_match_count: int
    fuzzy_match_count: int
    break_count: int


def run_reconciliation(broker_batch_id: UUID) -> ReconciliationResult:
    settings = get_settings()
    run_id = uuid4()

    with transaction() as conn:
        _assert_broker_batch(conn, broker_batch_id)
        conn.execute(
            text(
                """
                INSERT INTO reconciliation_runs (run_id, broker_batch_id, status)
                VALUES (:run_id, :broker_batch_id, 'RUNNING')
                """
            ),
            {"run_id": run_id, "broker_batch_id": broker_batch_id},
        )

        broker_rows = _fetch_unmatched_brokers(conn, broker_batch_id)
        ledger_rows = _fetch_unmatched_ledgers(conn)
        broker_frame = pd.DataFrame(broker_rows)
        ledger_frame = pd.DataFrame(ledger_rows)

        exact_matches = deterministic_exact_match(broker_frame, ledger_frame)
        exact_brokers = {match.broker_execution_id for match in exact_matches}
        exact_ledgers = {match.ledger_entry_id for match in exact_matches}

        fuzzy_matches = time_price_fuzzy_match(
            broker_frame,
            ledger_frame,
            exact_brokers,
            exact_ledgers,
            settings.recon_time_window_seconds,
            settings.recon_price_tolerance_pct,
        )
        all_matches = [*exact_matches, *fuzzy_matches]
        matched_brokers = {match.broker_execution_id for match in all_matches}
        matched_ledgers = {match.ledger_entry_id for match in all_matches}

        for match in all_matches:
            _insert_match(conn, run_id, match)
            _mark_transaction_state(
                conn,
                "broker_executions",
                "broker_execution_id",
                match.broker_execution_id,
                TransactionState.RECONCILED,
                "system:reconciliation",
                f"Reconciliation run {run_id} matched broker execution.",
            )
            _mark_transaction_state(
                conn,
                "internal_ledger_entries",
                "ledger_entry_id",
                match.ledger_entry_id,
                TransactionState.RECONCILED,
                "system:reconciliation",
                f"Reconciliation run {run_id} matched internal ledger entry.",
            )

        unmatched_brokers = [
            row for row in broker_rows if row["broker_execution_id"] not in matched_brokers
        ]
        unmatched_ledgers = [
            row for row in ledger_rows if row["ledger_entry_id"] not in matched_ledgers
        ]
        breaks = build_break_candidates(
            unmatched_brokers,
            unmatched_ledgers,
            settings.stale_valuation_hours,
        )
        for break_candidate in breaks:
            _insert_break_and_dlq(conn, run_id, break_candidate)

        exact_count = sum(1 for match in all_matches if match.match_pass == MatchPass.PASS_1_EXACT)
        fuzzy_count = sum(
            1 for match in all_matches if match.match_pass == MatchPass.PASS_2_TIME_PRICE_FUZZY
        )
        conn.execute(
            text(
                """
                UPDATE reconciliation_runs
                SET status = 'COMPLETED',
                    completed_at = now(),
                    exact_match_count = :exact_count,
                    fuzzy_match_count = :fuzzy_count,
                    break_count = :break_count
                WHERE run_id = :run_id
                """
            ),
            {
                "run_id": run_id,
                "exact_count": exact_count,
                "fuzzy_count": fuzzy_count,
                "break_count": len(breaks),
            },
        )

    return ReconciliationResult(run_id, exact_count, fuzzy_count, len(breaks))


def get_reconciliation_run(run_id: UUID) -> dict[str, Any] | None:
    with transaction() as conn:
        result = conn.execute(
            text("SELECT * FROM reconciliation_runs WHERE run_id = :run_id"),
            {"run_id": run_id},
        ).mappings().first()
        return dict(result) if result else None


def _assert_broker_batch(conn: Any, broker_batch_id: UUID) -> None:
    batch = conn.execute(
        text(
            """
            SELECT batch_id
            FROM ingestion_batches
            WHERE batch_id = :batch_id
              AND source_type IN ('BROKER_EXECUTION_CSV', 'ZERODHA_TRADEBOOK_CSV')
            """
        ),
        {"batch_id": broker_batch_id},
    ).first()
    if batch is None:
        raise ValueError(f"broker batch not found: {broker_batch_id}")


def _fetch_unmatched_brokers(conn: Any, broker_batch_id: UUID) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """
            SELECT
              broker_execution_id, external_tx_id, trade_date, execution_ts, settlement_date,
              isin, symbol, side, quantity, price, gross_amount, currency,
              counterparty_code, state
            FROM broker_executions
            WHERE batch_id = :broker_batch_id
              AND state = 'INGESTED'
              AND NOT EXISTS (
                SELECT 1 FROM reconciliation_matches m
                WHERE m.broker_execution_id = broker_executions.broker_execution_id
              )
            FOR UPDATE
            """
        ),
        {"broker_batch_id": broker_batch_id},
    ).mappings()
    return [dict(row) for row in rows]


def _fetch_unmatched_ledgers(conn: Any) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """
            SELECT
              ledger_entry_id, internal_tx_id, trade_date, booked_ts, isin, symbol, side,
              quantity, booked_price, booked_amount, currency, counterparty_code,
              valuation_ts, state
            FROM internal_ledger_entries
            WHERE state = 'INGESTED'
              AND NOT EXISTS (
                SELECT 1 FROM reconciliation_matches m
                WHERE m.ledger_entry_id = internal_ledger_entries.ledger_entry_id
              )
            FOR UPDATE
            """
        )
    ).mappings()
    return [dict(row) for row in rows]


def _insert_match(conn: Any, run_id: UUID, match: MatchCandidate) -> None:
    conn.execute(
        text(
            """
            INSERT INTO reconciliation_matches (
              match_id, run_id, broker_execution_id, ledger_entry_id, match_pass,
              time_delta_ms, price_delta_bps, amount_delta
            )
            VALUES (
              :match_id, :run_id, :broker_execution_id, :ledger_entry_id, :match_pass,
              :time_delta_ms, :price_delta_bps, :amount_delta
            )
            """
        ),
        {
            "match_id": uuid4(),
            "run_id": run_id,
            "broker_execution_id": match.broker_execution_id,
            "ledger_entry_id": match.ledger_entry_id,
            "match_pass": match.match_pass.value,
            "time_delta_ms": match.time_delta_ms,
            "price_delta_bps": match.price_delta_bps,
            "amount_delta": match.amount_delta,
        },
    )


def _insert_break_and_dlq(conn: Any, run_id: UUID, break_candidate: BreakCandidate) -> None:
    break_id = uuid4()
    conn.execute(
        text(
            """
            INSERT INTO reconciliation_breaks (
              break_id, run_id, broker_execution_id, ledger_entry_id, flag, severity, details
            )
            VALUES (
              :break_id, :run_id, :broker_execution_id, :ledger_entry_id,
              :flag, :severity, CAST(:details AS jsonb)
            )
            """
        ),
        {
            "break_id": break_id,
            "run_id": run_id,
            "broker_execution_id": break_candidate.broker_execution_id,
            "ledger_entry_id": break_candidate.ledger_entry_id,
            "flag": break_candidate.flag.value,
            "severity": break_candidate.severity,
            "details": _to_json(break_candidate.details),
        },
    )

    if break_candidate.broker_execution_id:
        _mark_transaction_state(
            conn,
            "broker_executions",
            "broker_execution_id",
            break_candidate.broker_execution_id,
            TransactionState.UNRECONCILED,
            "system:reconciliation",
            f"Reconciliation run {run_id} routed broker execution to break queue.",
        )
    if break_candidate.ledger_entry_id:
        _mark_transaction_state(
            conn,
            "internal_ledger_entries",
            "ledger_entry_id",
            break_candidate.ledger_entry_id,
            TransactionState.UNRECONCILED,
            "system:reconciliation",
            f"Reconciliation run {run_id} routed ledger entry to break queue.",
        )

    conn.execute(
        text(
            """
            INSERT INTO dead_letter_queue (dlq_id, break_id, reason, payload)
            VALUES (:dlq_id, :break_id, :reason, CAST(:payload AS jsonb))
            """
        ),
        {
            "dlq_id": uuid4(),
            "break_id": break_id,
            "reason": break_candidate.flag.value,
            "payload": _to_json(
                {
                    "run_id": str(run_id),
                    "flag": break_candidate.flag.value,
                    "severity": break_candidate.severity,
                    "details": break_candidate.details,
                }
            ),
        },
    )
    _insert_audit_log(
        conn,
        "reconciliation_break",
        break_id,
        None,
        TransactionState.UNRECONCILED.value,
        "system:reconciliation",
        f"Reconciliation run {run_id} created break and DLQ event.",
        {
            "flag": break_candidate.flag.value,
            "severity": break_candidate.severity,
            "broker_execution_id": str(break_candidate.broker_execution_id)
            if break_candidate.broker_execution_id
            else None,
            "ledger_entry_id": str(break_candidate.ledger_entry_id)
            if break_candidate.ledger_entry_id
            else None,
        },
    )


def _mark_transaction_state(
    conn: Any,
    table_name: str,
    id_column: str,
    entity_id: UUID,
    new_state: TransactionState,
    actor: str,
    justification: str,
) -> None:
    previous = conn.execute(
        text(f"SELECT state FROM {table_name} WHERE {id_column} = :entity_id FOR UPDATE"),
        {"entity_id": entity_id},
    ).scalar_one()

    conn.execute(
        text(f"UPDATE {table_name} SET state = :new_state WHERE {id_column} = :entity_id"),
        {"new_state": new_state.value, "entity_id": entity_id},
    )
    _insert_audit_log(
        conn,
        table_name,
        entity_id,
        previous,
        new_state.value,
        actor,
        justification,
        {"table_name": table_name, "id_column": id_column},
    )


def _insert_audit_log(
    conn: Any,
    entity_type: str,
    entity_id: UUID,
    previous_state: str | None,
    new_state: str,
    actor: str,
    justification: str,
    event_payload: dict[str, Any],
) -> None:
    conn.execute(
        text(
            """
            INSERT INTO audit_log (
              audit_id, entity_type, entity_id, previous_state, new_state, actor,
              justification, event_payload
            )
            VALUES (
              :audit_id, :entity_type, :entity_id, :previous_state, :new_state,
              :actor, :justification, CAST(:event_payload AS jsonb)
            )
            """
        ),
        {
            "audit_id": uuid4(),
            "entity_type": entity_type,
            "entity_id": entity_id,
            "previous_state": previous_state,
            "new_state": new_state,
            "actor": actor,
            "justification": justification,
            "event_payload": _to_json(event_payload),
        },
    )


def _to_json(value: Any) -> str:
    return json.dumps(value, default=str, separators=(",", ":"))
