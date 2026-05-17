from fastapi import APIRouter
from sqlalchemy import text

from app.db import transaction

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/reset")
def reset_demo_state() -> dict:
    """Wipe all reconciliation state for a clean demo run.

    Intended for the local demo loader. Truncates ingestion, broker, ledger,
    reconciliation, break, DLQ, audit, market-price, exposure, risk, and
    concentration tables in a single transaction with CASCADE.

    Note: TRUNCATE bypasses the BEFORE UPDATE/DELETE trigger that protects
    audit_log at row level — that trigger is for application-driven mutation,
    not DDL-level resets. Wrap this endpoint or remove it in any non-demo
    deployment.
    """
    tables = [
        "dead_letter_queue",
        "reconciliation_breaks",
        "reconciliation_matches",
        "reconciliation_runs",
        "audit_log",
        "concentration_alerts",
        "risk_results",
        "portfolio_exposures",
        "market_prices",
        "broker_executions",
        "internal_ledger_entries",
        "ingestion_batches",
    ]
    with transaction() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE "
                + ", ".join(tables)
                + " RESTART IDENTITY CASCADE"
            )
        )
    return {"status": "reset", "tables_truncated": tables}
