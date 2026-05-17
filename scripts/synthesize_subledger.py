"""Synthesize an internal sub-ledger JSON from a real Zerodha tradebook CSV.

The reconciliation engine needs TWO sources for the same trades: the broker
execution report and the internal sub-ledger. A real tradebook is just one
source. This script takes one tradebook and emits a believable second source
with deliberate, configurable breaks injected. It also writes a sidecar
ground-truth file so the engine's detection precision/recall can be scored.

Break taxonomy applied:
  * PRICE_MISMATCH    -- booked_price drifts vs broker price within tolerance
  * PRICE_MISMATCH    -- booked_price drifts beyond Pass-2 tolerance (a true break)
  * TIMESTAMP_DRIFT   -- booked_ts shifts vs execution_ts (within fuzzy window)
  * ORPHAN_BROKER     -- ledger row dropped (broker has it, ledger doesn't)
  * ORPHAN_LEDGER     -- phantom ledger row (ledger has it, broker doesn't)
  * STALE_VALUATION   -- valuation_ts is older than 2 trade days

Usage:
    python scripts/synthesize_subledger.py \\
        --input data/tradebook-FO.csv \\
        --out data/synthesized-ledger-FO.json \\
        --ground-truth data/ground-truth-FO.json \\
        --seed 42
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

# Make the project root importable when invoked as `python scripts/...`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.ingestion.zerodha_tradebook import normalize_zerodha_tradebook


def _to_internal_tx_id(broker_trade_id: str) -> str:
    # The engine's Pass 1 joins on external_tx_id == internal_tx_id, so we
    # keep the broker id as the internal id for non-phantom rows. (Realistic
    # internal systems rekey and carry a broker_reference column; supporting
    # that requires a schema column and engine change.)
    return str(broker_trade_id)


def _ts_iso(dt: datetime) -> str:
    return dt.astimezone(timezone(timedelta(hours=5, minutes=30))).isoformat()


def _broker_row_to_ledger(row: dict[str, Any], account_id: str | None) -> dict[str, Any]:
    quantity = Decimal(str(row["quantity"]))
    price = Decimal(str(row["price"]))
    return {
        "internal_tx_id": _to_internal_tx_id(row["external_tx_id"]),
        "trade_date": row["trade_date"].isoformat(),
        "booked_timestamp": _ts_iso(row["execution_ts"]),
        "isin": row["isin"],
        "symbol": row["symbol"],
        "instrument_type": row["instrument_type"],
        "underlying": row["underlying"],
        "expiry": row["expiry"].isoformat() if row["expiry"] else None,
        "strike": str(row["strike"]) if row["strike"] is not None else None,
        "lot_size": row["lot_size"],
        "side": row["side"],
        "quantity": str(quantity),
        "booked_price": str(price),
        "booked_amount": str((quantity * price).quantize(Decimal("0.0001"))),
        "currency": "INR",
        "counterparty_code": row["counterparty_code"],
        "account_id": account_id or row.get("account_id") or "INTERNAL-ACCT-001",
        "book": _book_for_segment(row["segment"]),
        "valuation_timestamp": _ts_iso(row["execution_ts"]),
        "source_timezone": "Asia/Kolkata",
        "_broker_trade_id": row["external_tx_id"],
    }


def _book_for_segment(segment: str) -> str:
    if segment.endswith("_FO"):
        return "DERIVATIVES_FO"
    if segment.endswith("_COM"):
        return "DERIVATIVES_COM"
    return "EQUITY_CASH"


def _drift_price(price: Decimal, bps: float, rng: random.Random) -> Decimal:
    direction = rng.choice([1, -1])
    new_price = price * (Decimal("1") + Decimal(str(direction * bps / 10_000)))
    return new_price.quantize(Decimal("0.00000001"))


def _drift_timestamp(ts_iso: str, seconds: float, rng: random.Random) -> str:
    parsed = datetime.fromisoformat(ts_iso)
    drift = timedelta(seconds=rng.uniform(-seconds, seconds))
    return _ts_iso(parsed + drift)


def _phantom_trade_id(rng: random.Random) -> str:
    return f"PHANTOM-{rng.randrange(10**9, 10**10)}"


def synthesize(
    broker_rows: list[dict[str, Any]],
    *,
    price_drift_rate: float,
    price_drift_bps_within: float,
    price_break_rate: float,
    price_break_bps: float,
    timestamp_drift_rate: float,
    timestamp_drift_seconds: float,
    drop_rate: float,
    phantom_rate: float,
    stale_valuation_rate: float,
    account_id: str | None,
    seed: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rng = random.Random(seed)
    ledger_rows: list[dict[str, Any]] = []
    ground_truth: dict[str, list[str]] = {
        "expected_exact_match": [],
        "expected_fuzzy_match_price_drift": [],
        "expected_fuzzy_match_timestamp_drift": [],
        "expected_break_price_mismatch": [],
        "expected_break_orphan_broker": [],
        "expected_break_orphan_ledger": [],
        "expected_break_stale_valuation": [],
    }

    for broker_row in broker_rows:
        broker_id = broker_row["external_tx_id"]

        # 1. Drop a small fraction of ledger rows -> ORPHAN_BROKER (broker side has no ledger counterpart)
        if rng.random() < drop_rate:
            ground_truth["expected_break_orphan_broker"].append(broker_id)
            continue

        ledger_row = _broker_row_to_ledger(broker_row, account_id=account_id)

        # 2. Within-tolerance price drift -> still matches in Pass 2
        # 3. Beyond-tolerance price drift -> PRICE_MISMATCH break
        # (mutually exclusive)
        roll = rng.random()
        if roll < price_break_rate:
            new_price = _drift_price(
                Decimal(ledger_row["booked_price"]), price_break_bps, rng
            )
            qty = Decimal(ledger_row["quantity"])
            ledger_row["booked_price"] = str(new_price)
            ledger_row["booked_amount"] = str(
                (qty * new_price).quantize(Decimal("0.0001"))
            )
            ground_truth["expected_break_price_mismatch"].append(broker_id)
        elif roll < price_break_rate + price_drift_rate:
            new_price = _drift_price(
                Decimal(ledger_row["booked_price"]), price_drift_bps_within, rng
            )
            qty = Decimal(ledger_row["quantity"])
            ledger_row["booked_price"] = str(new_price)
            ledger_row["booked_amount"] = str(
                (qty * new_price).quantize(Decimal("0.0001"))
            )
            ground_truth["expected_fuzzy_match_price_drift"].append(broker_id)
        else:
            ground_truth["expected_exact_match"].append(broker_id)

        # 4. Timestamp drift -> Pass 2 should still match it
        if rng.random() < timestamp_drift_rate:
            ledger_row["booked_timestamp"] = _drift_timestamp(
                ledger_row["booked_timestamp"], timestamp_drift_seconds, rng
            )
            ground_truth["expected_fuzzy_match_timestamp_drift"].append(broker_id)

        # 5. Stale valuation timestamp -> STALE_VALUATION flag
        if rng.random() < stale_valuation_rate:
            parsed = datetime.fromisoformat(ledger_row["valuation_timestamp"])
            ledger_row["valuation_timestamp"] = _ts_iso(parsed - timedelta(days=3))
            ground_truth["expected_break_stale_valuation"].append(broker_id)

        ledger_rows.append(ledger_row)

    # 6. Insert phantom rows -> ORPHAN_LEDGER (ledger side has no broker counterpart)
    phantom_target = int(len(broker_rows) * phantom_rate)
    for _ in range(phantom_target):
        seed_row = rng.choice(broker_rows)
        phantom_id = _phantom_trade_id(rng)
        phantom = _broker_row_to_ledger(seed_row, account_id=account_id)
        # Phantom rows MUST have a unique id that does not collide with any
        # broker row, otherwise Pass 1 would falsely match them.
        phantom["internal_tx_id"] = phantom_id
        phantom["_broker_trade_id"] = phantom_id
        # Nudge price so it isn't an accidental match against the seed row
        phantom["booked_price"] = str(
            _drift_price(Decimal(phantom["booked_price"]), 250.0, rng)
        )
        ledger_rows.append(phantom)
        ground_truth["expected_break_orphan_ledger"].append(phantom_id)

    summary = {
        "input_broker_rows": len(broker_rows),
        "output_ledger_rows": len(ledger_rows),
        "expected_counts": {k: len(v) for k, v in ground_truth.items()},
        "config": {
            "price_drift_rate": price_drift_rate,
            "price_drift_bps_within": price_drift_bps_within,
            "price_break_rate": price_break_rate,
            "price_break_bps": price_break_bps,
            "timestamp_drift_rate": timestamp_drift_rate,
            "timestamp_drift_seconds": timestamp_drift_seconds,
            "drop_rate": drop_rate,
            "phantom_rate": phantom_rate,
            "stale_valuation_rate": stale_valuation_rate,
            "seed": seed,
        },
    }
    return ledger_rows, {"summary": summary, "ground_truth": ground_truth}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Zerodha tradebook CSV")
    parser.add_argument(
        "--out", required=True, help="Output internal sub-ledger JSON path"
    )
    parser.add_argument(
        "--ground-truth",
        required=True,
        help="Output ground-truth JSON for scoring the reconciler",
    )
    parser.add_argument("--counterparty-code", default="ZERODHA")
    parser.add_argument("--account-id", default="INTERNAL-ACCT-001")
    parser.add_argument("--seed", type=int, default=42)

    # Break-injection knobs (all rates are fractions, 0.01 == 1%)
    parser.add_argument("--price-drift-rate", type=float, default=0.05)
    parser.add_argument("--price-drift-bps-within", type=float, default=1.5)
    parser.add_argument("--price-break-rate", type=float, default=0.02)
    parser.add_argument("--price-break-bps", type=float, default=25.0)
    parser.add_argument("--timestamp-drift-rate", type=float, default=0.03)
    parser.add_argument("--timestamp-drift-seconds", type=float, default=4.0)
    parser.add_argument("--drop-rate", type=float, default=0.01)
    parser.add_argument("--phantom-rate", type=float, default=0.01)
    parser.add_argument("--stale-valuation-rate", type=float, default=0.01)

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise SystemExit(f"input not found: {input_path}")

    content = input_path.read_bytes()
    broker_rows = normalize_zerodha_tradebook(
        content,
        counterparty_code=args.counterparty_code,
        account_id=args.account_id,
    )

    ledger_rows, scoring = synthesize(
        broker_rows,
        price_drift_rate=args.price_drift_rate,
        price_drift_bps_within=args.price_drift_bps_within,
        price_break_rate=args.price_break_rate,
        price_break_bps=args.price_break_bps,
        timestamp_drift_rate=args.timestamp_drift_rate,
        timestamp_drift_seconds=args.timestamp_drift_seconds,
        drop_rate=args.drop_rate,
        phantom_rate=args.phantom_rate,
        stale_valuation_rate=args.stale_valuation_rate,
        account_id=args.account_id,
        seed=args.seed,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps({"ledger_entries": ledger_rows}, indent=2, default=str)
    )

    gt_path = Path(args.ground_truth)
    gt_path.parent.mkdir(parents=True, exist_ok=True)
    gt_path.write_text(json.dumps(scoring, indent=2, default=str))

    summary = scoring["summary"]
    print(f"wrote {len(ledger_rows)} ledger rows -> {out_path}")
    print(f"wrote ground truth -> {gt_path}")
    print("expected counts:")
    for k, v in summary["expected_counts"].items():
        print(f"  {k:42s} {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
