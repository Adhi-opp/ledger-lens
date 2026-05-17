from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import text

from app.db import transaction
from app.domain.enums import TransactionState
from app.ledger.audit import insert_audit_log


def list_breaks(state: TransactionState | None = None, limit: int = 100) -> list[dict[str, Any]]:
    with transaction() as conn:
        if state:
            rows = conn.execute(
                text(
                    """
                    SELECT *
                    FROM reconciliation_breaks
                    WHERE state = :state
                    ORDER BY created_at DESC
                    LIMIT :limit
                    """
                ),
                {"state": state.value, "limit": limit},
            ).mappings()
        else:
            rows = conn.execute(
                text(
                    """
                    SELECT *
                    FROM reconciliation_breaks
                    ORDER BY created_at DESC
                    LIMIT :limit
                    """
                ),
                {"limit": limit},
            ).mappings()
        return [dict(row) for row in rows]


def resolve_break_override(
    break_id: UUID,
    actor: str,
    justification: str,
) -> dict[str, Any]:
    if len(justification.strip()) < 12:
        raise ValueError("justification must contain at least 12 non-whitespace characters")

    with transaction() as conn:
        break_row = conn.execute(
            text(
                """
                SELECT *
                FROM reconciliation_breaks
                WHERE break_id = :break_id
                FOR UPDATE
                """
            ),
            {"break_id": break_id},
        ).mappings().first()
        if break_row is None:
            raise ValueError(f"break not found: {break_id}")

        previous_state = break_row["state"]
        conn.execute(
            text(
                """
                UPDATE reconciliation_breaks
                SET state = 'RESOLVED_OVERRIDE', resolved_at = now()
                WHERE break_id = :break_id
                """
            ),
            {"break_id": break_id},
        )
        insert_audit_log(
            conn,
            "reconciliation_break",
            break_id,
            previous_state,
            TransactionState.RESOLVED_OVERRIDE.value,
            actor,
            justification,
            {
                "action": "manual_or_system_override",
                "flag": break_row["flag"],
                "severity": break_row["severity"],
            },
        )

        broker_id = break_row["broker_execution_id"]
        ledger_id = break_row["ledger_entry_id"]
        if broker_id:
            _set_state_with_audit(
                conn,
                "broker_executions",
                "broker_execution_id",
                broker_id,
                TransactionState.RESOLVED_OVERRIDE,
                actor,
                justification,
            )
        if ledger_id:
            _set_state_with_audit(
                conn,
                "internal_ledger_entries",
                "ledger_entry_id",
                ledger_id,
                TransactionState.RESOLVED_OVERRIDE,
                actor,
                justification,
            )

        updated = conn.execute(
            text("SELECT * FROM reconciliation_breaks WHERE break_id = :break_id"),
            {"break_id": break_id},
        ).mappings().one()
        return dict(updated)


def _set_state_with_audit(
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
        {"entity_id": entity_id, "new_state": new_state.value},
    )
    insert_audit_log(
        conn,
        table_name,
        entity_id,
        previous,
        new_state.value,
        actor,
        justification,
        {"break_resolution": True, "table_name": table_name},
    )
