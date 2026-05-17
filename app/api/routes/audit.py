from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import text

from app.db import transaction

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def list_audit_events(
    run_id: UUID | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    actor_contains: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> list[dict]:
    """List immutable audit events, joined with the originating reconciliation run when known.

    Filtering is composable:
      - run_id           : events tied (directly or transitively) to a single run
      - entity_type      : reconciliation_break / broker_executions / internal_ledger_entries
      - actor_contains   : substring match on actor (e.g. 'ops.analyst')
    """
    clauses: list[str] = []
    params: dict[str, object] = {"limit": limit}

    if entity_type:
        clauses.append("a.entity_type = :entity_type")
        params["entity_type"] = entity_type
    if actor_contains:
        clauses.append("a.actor ILIKE :actor_pattern")
        params["actor_pattern"] = f"%{actor_contains}%"
    if run_id is not None:
        # Either the event payload carries the run id, or the entity is a
        # break/match row attached to that run.
        clauses.append(
            "("
            "  a.event_payload @> jsonb_build_object('run_id', :run_id::text)"
            "  OR EXISTS ("
            "    SELECT 1 FROM reconciliation_breaks rb"
            "    WHERE rb.break_id = a.entity_id AND rb.run_id = :run_id"
            "  )"
            ")"
        )
        params["run_id"] = str(run_id)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with transaction() as conn:
        rows = conn.execute(
            text(
                f"""
                SELECT
                  a.audit_id, a.entity_type, a.entity_id, a.previous_state,
                  a.new_state, a.actor, a.justification, a.event_payload,
                  a.created_at,
                  CASE
                    WHEN a.actor LIKE 'system:%' THEN 'SYSTEM'
                    ELSE 'HUMAN'
                  END AS actor_kind,
                  COALESCE(
                    (a.event_payload ->> 'run_id')::uuid,
                    (SELECT rb.run_id FROM reconciliation_breaks rb
                     WHERE rb.break_id = a.entity_id LIMIT 1)
                  ) AS resolved_run_id
                FROM audit_log a
                {where_sql}
                ORDER BY a.created_at DESC
                LIMIT :limit
                """
            ),
            params,
        ).mappings()
        return [dict(row) for row in rows]
