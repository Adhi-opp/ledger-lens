from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text

from app.db import transaction
from app.reconciliation.engine import get_reconciliation_run, run_reconciliation
from app.schemas.reconciliation import ReconciliationRunRequest, ReconciliationRunResponse

router = APIRouter(prefix="/reconciliation", tags=["reconciliation"])


@router.post("/runs", response_model=ReconciliationRunResponse)
def create_reconciliation_run(request: ReconciliationRunRequest) -> ReconciliationRunResponse:
    try:
        result = run_reconciliation(request.broker_batch_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ReconciliationRunResponse(**result.__dict__)


@router.get("/runs")
def list_reconciliation_runs(limit: int = Query(default=20, ge=1, le=200)) -> list[dict]:
    """List recent reconciliation runs with STP rate and break breakdown."""
    with transaction() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                  r.run_id,
                  r.broker_batch_id,
                  r.started_at,
                  r.completed_at,
                  r.status,
                  r.exact_match_count,
                  r.fuzzy_match_count,
                  r.break_count,
                  ib.source_name,
                  ib.file_name,
                  COALESCE(
                    CASE
                      WHEN (r.exact_match_count + r.fuzzy_match_count + r.break_count) > 0
                      THEN (r.exact_match_count + r.fuzzy_match_count)::numeric
                           / (r.exact_match_count + r.fuzzy_match_count + r.break_count)
                      ELSE 0
                    END,
                    0
                  ) AS stp_rate,
                  (
                    SELECT jsonb_object_agg(flag, cnt)
                    FROM (
                      SELECT flag, count(*) AS cnt
                      FROM reconciliation_breaks
                      WHERE run_id = r.run_id
                      GROUP BY flag
                    ) f
                  ) AS break_breakdown
                FROM reconciliation_runs r
                LEFT JOIN ingestion_batches ib ON ib.batch_id = r.broker_batch_id
                ORDER BY r.started_at DESC
                LIMIT :limit
                """
            ),
            {"limit": limit},
        ).mappings()
        return [dict(row) for row in rows]


@router.get("/runs/{run_id}")
def read_reconciliation_run(run_id: UUID) -> dict:
    run = get_reconciliation_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="reconciliation run not found")
    return run
