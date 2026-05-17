from pathlib import Path
from uuid import uuid4

import pandas as pd

from app.ingestion.broker_csv import normalize_broker_csv
from app.ingestion.subledger_json import normalize_subledger_json
from app.reconciliation.passes import deterministic_exact_match, time_price_fuzzy_match
from app.reconciliation.rules import build_break_candidates


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_reconciliation_fixture_covers_exact_fuzzy_and_breaks() -> None:
    brokers = normalize_broker_csv((FIXTURES / "broker_execution_report_nse.csv").read_bytes())
    ledgers = normalize_subledger_json((FIXTURES / "internal_subledger_snapshot.json").read_bytes())
    for row in brokers:
        row["broker_execution_id"] = uuid4()
        row["state"] = "INGESTED"
    for row in ledgers:
        row["ledger_entry_id"] = uuid4()
        row["state"] = "INGESTED"

    broker_frame = pd.DataFrame(brokers)
    ledger_frame = pd.DataFrame(ledgers)
    exact = deterministic_exact_match(broker_frame, ledger_frame)
    fuzzy = time_price_fuzzy_match(
        broker_frame,
        ledger_frame,
        {match.broker_execution_id for match in exact},
        {match.ledger_entry_id for match in exact},
        time_window_seconds=5,
        price_tolerance_pct=0.0002,
    )

    matched_brokers = {match.broker_execution_id for match in [*exact, *fuzzy]}
    matched_ledgers = {match.ledger_entry_id for match in [*exact, *fuzzy]}
    breaks = build_break_candidates(
        [row for row in brokers if row["broker_execution_id"] not in matched_brokers],
        [row for row in ledgers if row["ledger_entry_id"] not in matched_ledgers],
        stale_valuation_hours=24,
    )

    assert len(exact) == 1
    assert len(fuzzy) == 1
    assert sorted(break_item.flag.value for break_item in breaks) == [
        "ORPHAN_TX",
        "PRICE_MISMATCH",
        "STALE_VALUATION",
    ]
