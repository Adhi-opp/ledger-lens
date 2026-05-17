#!/usr/bin/env bash
# LedgerLens one-command demo loader.
#
# Synthesizes the internal sub-ledger from your real broker tradebook, uploads
# both sides to the API, and triggers a reconciliation run. Prints the
# workbench URL when done.
#
# Usage:
#   scripts/demo_load.sh                       # uses data/tradebook-FO.csv
#   scripts/demo_load.sh data/tradebook-EQ.csv # custom input
#
# Env overrides:
#   API_BASE        default http://localhost:8000
#   SOURCE_LABEL    default derived from input filename
#   ACCOUNT_ID      default DEMO-ACCT
#   SEED            default 42

set -euo pipefail

# ---- inputs ----------------------------------------------------------------
INPUT="${1:-data/tradebook-FO.csv}"
API_BASE="${API_BASE:-http://localhost:8000}"
ACCOUNT_ID="${ACCOUNT_ID:-DEMO-ACCT}"
SEED="${SEED:-42}"

if [[ ! -f "$INPUT" ]]; then
  echo "✗ Input file not found: $INPUT" >&2
  echo "  Drop a Zerodha tradebook CSV at that path and rerun." >&2
  exit 1
fi

# Derive a stable label and output paths from the input filename
BASE_NAME=$(basename "$INPUT" .csv)
SOURCE_LABEL="${SOURCE_LABEL:-ZERODHA_${BASE_NAME##*-}}"
LEDGER_OUT="data/synthesized-ledger-${BASE_NAME##*-}.json"
GROUND_OUT="data/ground-truth-${BASE_NAME##*-}.json"

# ---- helpers ---------------------------------------------------------------
say() { printf "\033[1m▸\033[0m %s\n" "$*"; }
ok()  { printf "\033[32m✓\033[0m %s\n" "$*"; }
die() { printf "\033[31m✗\033[0m %s\n" "$*" >&2; exit 1; }

# Extract a JSON field from stdin. Uses python so we don't depend on jq.
json_field() {
  python -c "import sys, json; d = json.load(sys.stdin); print(d.get('$1', ''))"
}

# ---- step 0: API health ----------------------------------------------------
say "Checking API at $API_BASE"
if ! curl -fsS "$API_BASE/health" > /dev/null 2>&1; then
  die "API not reachable. Start it with: docker compose up -d --build"
fi
ok "API healthy"

# ---- step 0.5: reset previous demo state -----------------------------------
say "Resetting previous reconciliation state"
curl -fsS -X POST "$API_BASE/admin/reset" > /dev/null
ok "State cleared"

# ---- step 1: synthesize the internal sub-ledger ----------------------------
say "Synthesizing internal sub-ledger from $INPUT (seed=$SEED)"
python scripts/synthesize_subledger.py \
  --input "$INPUT" \
  --out "$LEDGER_OUT" \
  --ground-truth "$GROUND_OUT" \
  --seed "$SEED" \
  --account-id "$ACCOUNT_ID" > /dev/null
ok "Wrote $LEDGER_OUT and $GROUND_OUT"

# ---- step 2: ingest broker tradebook --------------------------------------
say "Ingesting broker side: $INPUT"
BROKER_RESP=$(curl -fsS -X POST \
  "$API_BASE/ingestion/zerodha-tradebook?source_name=${SOURCE_LABEL}&counterparty_code=ZERODHA&account_id=${ACCOUNT_ID}" \
  -F "file=@$INPUT")
BROKER_BATCH=$(echo "$BROKER_RESP" | json_field batch_id)
BROKER_ROWS=$(echo "$BROKER_RESP" | json_field row_count)
[[ -n "$BROKER_BATCH" ]] || die "broker upload returned no batch_id: $BROKER_RESP"
ok "Broker batch $BROKER_BATCH ($BROKER_ROWS rows)"

# ---- step 3: ingest synthesized internal ledger ----------------------------
say "Ingesting ledger side: $LEDGER_OUT"
LEDGER_RESP=$(curl -fsS -X POST \
  "$API_BASE/ingestion/internal-ledger?source_name=SYNTH_${SOURCE_LABEL}" \
  -F "file=@$LEDGER_OUT")
LEDGER_BATCH=$(echo "$LEDGER_RESP" | json_field batch_id)
LEDGER_ROWS=$(echo "$LEDGER_RESP" | json_field row_count)
[[ -n "$LEDGER_BATCH" ]] || die "ledger upload returned no batch_id: $LEDGER_RESP"
ok "Ledger batch $LEDGER_BATCH ($LEDGER_ROWS rows)"

# ---- step 4: run reconciliation -------------------------------------------
say "Running reconciliation"
RECON_RESP=$(curl -fsS -X POST "$API_BASE/reconciliation/runs" \
  -H "Content-Type: application/json" \
  -d "{\"broker_batch_id\": \"$BROKER_BATCH\"}")
RUN_ID=$(echo "$RECON_RESP" | json_field run_id)
EXACT=$(echo "$RECON_RESP" | json_field exact_match_count)
FUZZY=$(echo "$RECON_RESP" | json_field fuzzy_match_count)
BREAKS=$(echo "$RECON_RESP" | json_field break_count)
[[ -n "$RUN_ID" ]] || die "reconciliation returned no run_id: $RECON_RESP"

TOTAL=$((EXACT + FUZZY + BREAKS))
if [[ "$TOTAL" -gt 0 ]]; then
  STP=$(python -c "print(f'{(($EXACT + $FUZZY) / $TOTAL) * 100:.2f}')")
else
  STP="0.00"
fi

# ---- summary ---------------------------------------------------------------
printf "\n\033[1mReconciliation complete\033[0m\n"
printf "  run_id       %s\n" "$RUN_ID"
printf "  source       %s\n" "$INPUT"
printf "  exact (P1)   %s\n" "$EXACT"
printf "  fuzzy (P2)   %s\n" "$FUZZY"
printf "  breaks       %s\n" "$BREAKS"
printf "  STP rate     %s%%\n" "$STP"
printf "\n\033[1mOpen the workbench →\033[0m  http://localhost:3000/breaks\n"
