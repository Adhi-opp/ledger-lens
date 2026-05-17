# LedgerLens

**Two-sided trade reconciliation, break management, and audit-enforced override workflow — built around real NSE F&O tradebook data.**

LedgerLens models how an institutional middle-office team actually works: the broker says one thing, the internal ledger says another, and someone has to find the deltas before they hit the GL or contaminate downstream risk. This isn't a dashboard on top of clean data. It's a control system that produces clean data.

## Scoreboard (real data)

Run against the maintainer's own Zerodha F&O tradebook — 1,103 NIFTY / BANKNIFTY / HINDPETRO / commodity option & future trades over 60 days:

| Metric | Result |
| :-- | :-- |
| Trades processed | 1,103 |
| Pass 1 exact matches | 1,008 |
| Pass 2 fuzzy matches (time/price tolerant) | 60 |
| Breaks routed to DLQ | 46 |
| → PRICE_MISMATCH | 22 |
| → ORPHAN_TX | 13 |
| → STALE_VALUATION | 11 |
| **Straight-through-processing rate** | **95.87%** |

The synthetic-break generator injects ~5% breaks with known ground truth, so the engine's detection precision and recall can be scored.

## What the platform does

```text
┌──────────────────────┐        ┌──────────────────────┐
│  Broker tradebook    │        │ Internal sub-ledger  │
│  (Zerodha CSV)       │        │ (institutional JSON) │
└──────────┬───────────┘        └──────────┬───────────┘
           │                               │
           └───────────────┬───────────────┘
                           ▼
                ┌────────────────────┐
                │  Reconciliation    │
                │  Pass 1 — exact    │  ← tx_id + symbol + qty + amount
                │  Pass 2 — fuzzy    │  ← Δt ≤ 5s, Δprice ≤ 2 bps
                └─────────┬──────────┘
                          │
                ┌─────────┴──────────┐
        matched │                    │ unmatched
                ▼                    ▼
       ┌─────────────────┐  ┌──────────────────┐
       │ RECONCILED      │  │ Break taxonomy   │
       │ state (auditable│  │ + DLQ + audit log│
       │  state machine) │  └────────┬─────────┘
       └─────────────────┘           │
                                     ▼
                          ┌─────────────────────┐
                          │ Ops analyst:        │
                          │ side-by-side diff → │
                          │ override w/ 12-char │
                          │ justification →     │
                          │ immutable audit row │
                          └─────────────────────┘
```

A trade is not "real" to the risk engine until it has matched on both sides. Risk computed on un-reconciled state is a lie — concentration limits trip on phantom positions, VaR understates exposure if rows were dropped. LedgerLens enforces that risk only consumes verified state.

## Why this is hard

Broker files and internal ledgers disagree all the time. Not because anyone is lying:

- **Clearing fees** push broker price ≠ booked price by a fraction of a bp.
- **Settlement cycle drift** means the broker's intra-day execution timestamp doesn't match the ledger's end-of-day booking timestamp.
- **Currency rounding** at the FX cut-off bites multi-currency books.
- **Dropped rows** from a flaky ETL run leave broker-side trades with no internal counterpart.
- **Phantom rows** appear when an internal system books an entry that was never actually executed.
- **Stale marks** mean an internal valuation timestamp is hours old and shouldn't feed risk yet.

Each of these has a name, a flag, an analyst workflow, and a regulatory expectation that the resolution is *audited*.

## Break taxonomy

| Flag | Meaning | Operational action |
| :-- | :-- | :-- |
| `PRICE_MISMATCH` | Same transaction id matched on both sides, but price or amount diverges beyond tolerance | Confirm whether ledger price reflects clearing-fee / FX / settlement-cycle adjustment. Override with justification if intentional; escalate otherwise. |
| `ORPHAN_TX` | One side has the trade, the other side doesn't | Verify with middle office whether the booking was missed (broker-orphan) or speculatively booked (ledger-orphan). |
| `STALE_VALUATION` | Internal ledger entry's `valuation_ts` exceeds the staleness window | Refresh mark-to-market before consuming in risk. |

Every break is routed to the dead-letter queue with a structured payload. Nothing is silently re-tried.

## The product — page by page

### Overview (`/`)

- 5-tile horizontal KPI strip: latest STP rate, active breaks, Pass-1 / Pass-2 counts, lifetime STP
- Break taxonomy card with proportional bars per flag
- Latest-run funnel (exact / fuzzy / breaks as a single proportional bar + numeric tiles)
- Run history table

### Breaks workbench (`/breaks`) — the hero page

- True split-pane: left = break queue, right = investigation panel
- URL-state selection (`/breaks?selected=<id>`) — refresh-safe and screenshot-friendly
- Filter strip: flag (ALL / PRICE_MISMATCH / ORPHAN_TX / STALE_VALUATION) and state (UNRECONCILED / RESOLVED_OVERRIDE)
- Detail panel: identity header, **suggested-action banner** specific to the flag, 3-column field-by-field diff with mismatching rows highlighted, compliance override form (with 12-char minimum justification), inline audit timeline
- The pivot from analyst-clicks-row → side-by-side diff opens in the same view, no route change

### Audit log (`/audit`)

- Events grouped by reconciliation run, ordered most-recent first
- Per-event: timestamp, actor (SYSTEM vs HUMAN badge), entity type, state transition, justification quote, deep-link back to the originating break
- Filterable by entity type, by run id, by actor substring
- Pulls directly from the immutable `audit_log` table — `BEFORE UPDATE/DELETE` triggers reject any mutation attempt at the DB level

### Top operational bar (every page)

Persistent function bar showing environment, currency, active run id, source name, and live STP / matched / breaks counters. The point is to never lose operational context as the analyst moves between screens.

## Quick start

```bash
# 1. Start the API (port 8000) and Postgres
docker compose up -d --build

# 2. Start the workbench (port 3000)
cd web && npm install && npm run dev
```

Once both are up, drop any Zerodha tradebook CSV at `data/tradebook-FO.csv`
(schema documented in [`data/README.md`](data/README.md)) and run the loader:

```bash
# macOS / Linux / Git Bash
bash scripts/demo_load.sh

# Windows PowerShell
.\scripts\demo_load.ps1
```

In ~3 seconds the loader:

1. Resets prior reconciliation state (`POST /admin/reset`)
2. Synthesizes the internal sub-ledger from your tradebook (`scripts/synthesize_subledger.py`)
3. Uploads both sides to the API
4. Triggers a reconciliation run
5. Prints the STP scoreboard and the workbench URL

```text
Reconciliation complete
  run_id       ed441919-…
  source       data/tradebook-FO.csv
  exact (P1)   1008
  fuzzy (P2)   60
  breaks       46
  STP rate     95.87%

Open the workbench →  http://localhost:3000/breaks
```

From there everything happens in the browser. Use a different file with
`bash scripts/demo_load.sh data/tradebook-EQ.csv`. The loader is idempotent —
run it as often as you want, you always end up with a clean demo set.

### What's actually happening

LedgerLens reconciles **two files that should agree about the same trades**:
what the broker said happened, and what the internal books say happened. In
real institutions, both files come naturally from different systems. For a
single-user demo, the synthesizer derives the second file from your real
tradebook with deliberate, controlled disagreements injected (wrong prices on
~2% of rows, dropped rows, phantom rows, stale valuations). The reconciliation
engine doesn't know one side is synthetic.

### Manual / API-first usage

If you'd rather drive each step by hand, the API is browsable at
`http://localhost:8000/docs`. The relevant endpoints are:

- `POST /admin/reset` — clear state for a fresh run
- `POST /ingestion/zerodha-tradebook` — upload a broker CSV
- `POST /ingestion/internal-ledger` — upload a sub-ledger JSON
- `POST /reconciliation/runs` — kick off matching (takes a broker `batch_id`)
- `GET /breaks` / `GET /breaks/{id}` — inspect output programmatically

There is no dedicated ingestion UI page — institutional pipelines pick files
off SFTP drops or Kafka topics on a schedule, so a web form would be a
misleading abstraction. The workbench focuses on what an analyst actually
does: triage breaks, investigate, override with audit.

## Architecture

| Layer | Choice | Why |
| :-- | :-- | :-- |
| System of record | PostgreSQL 16 | Strict transactional integrity for ledger mutations. Audit log triggers enforce immutability at the DB. |
| Compute | Pandas + NumPy | Vectorized batch matching. Used only where the join is the work; cursor-style logic stays in Postgres. |
| API | FastAPI | Async file uploads, auto-generated OpenAPI docs, Pydantic schemas at every boundary. |
| Frontend | Next.js 16 (App Router) + Tailwind v4 | Server components for data-bound pages; client island for the override form. URL-state selection over component state. |
| Symbol parsing | Custom regex (monthly + weekly + FUT) | Zerodha encodes monthly options as `NIFTY26MAR23200PE` and weeklies as `NIFTY2640722600PE` — both are parsed deterministically. |
| Synthetic data | Seeded RNG with ground-truth sidecar | Deterministic break injection. Each run emits the expected match/break counts so the engine can be scored. |

### Design choices worth flagging

- **Postgres is the only durable state.** Pandas frames are transient and live only inside reconciliation passes.
- **Every state transition writes an `audit_log` row.** Even system-generated transitions (e.g. broker_execution moving from INGESTED → RECONCILED) are audited. The override flow on top is just one more actor.
- **`audit_log` has a `BEFORE UPDATE OR DELETE` trigger** (`prevent_audit_log_mutation`) that raises an exception. The table is append-only at the database level, not just by convention.
- **Pass 2 join key was changed from `isin` to `symbol`** because F&O instruments have no ISIN. Equity cash still resolves correctly because symbol→ISIN is 1:1 within an exchange.
- **F&O instrument taxonomy lives in the schema** (`instrument_type`, `underlying`, `expiry`, `strike`, `lot_size`) — not just in the raw payload — so downstream queries can group by underlying instead of by tradingsymbol.

## What it is NOT

To pre-empt the wrong recruiter question:

- Not a trading platform. There is no order entry, no execution, no positions monitor.
- Not a real-time system. Reconciliation is batch, by design — it runs against ingested files.
- Not a pricing or quant-research engine. There is no Black-Scholes, no SPAN-equivalent margin. The risk module is intentionally minimal.
- Not multi-tenant. Single account, single environment.

It IS an operational control system for the post-trade lifecycle. Apple Finance R2R, GS Strategic Data Services, JPM CCR tooling — those teams build platforms that look like this.

## Limitations (worth being honest about)

These are the rough edges I'd address before any production claim:

- **Pass 1 requires `external_tx_id == internal_tx_id`.** Real institutional ledgers rekey and carry a separate `broker_reference` column. Fix: add the column + rewrite Pass 1's join.
- **STALE_VALUATION shadows ORPHAN_TX for ledger orphans** when their valuation timestamps are old vs `now()`. A trade can legitimately be both. Fix: stop using flag as a discriminated union; allow multiple flags per break.
- **No pagination on the workbench / audit page.** Fine at 46 breaks and 200 audit events. Would need cursor-based pagination at scale.
- **No ingestion UI.** API-only. Acceptable for a demo; would be the first add for an operator-facing build.

## Project structure

```text
.
├── app/                          # FastAPI service
│   ├── api/routes/               # admin, audit, breaks, health, ingestion, reconciliation, risk
│   ├── domain/                   # instrument taxonomy, symbol parser, validators
│   ├── ingestion/                # zerodha_tradebook, broker_csv, subledger_json
│   ├── reconciliation/           # engine + passes (Pass 1 exact, Pass 2 fuzzy)
│   ├── ledger/                   # state machine, DLQ, audit
│   └── risk/                     # exposure, VaR, concentration (minimal)
├── db/schema.sql                 # Postgres DDL: enums, tables, triggers, indexes
├── scripts/
│   ├── demo_load.sh / .ps1       # one-command demo loader (reset → ingest → reconcile)
│   └── synthesize_subledger.py   # Real tradebook → synthetic ledger + ground-truth
├── data/                         # local-only, gitignored, holds your real tradebooks
├── docs/
│   └── demo-script.md            # 60-90s Loom walkthrough script
├── tests/                        # unit + fixtures
└── web/                          # Next.js 16 workbench
    └── src/
        ├── app/                  # overview, breaks workbench, audit
        ├── components/           # ui primitives, workbench split-pane, top bar
        └── lib/                  # api client, formatters
```

## Screenshots

> *Coming in the next pass — placeholder section. The workbench is the hero shot.*
>
> - `docs/screenshots/breaks-workbench.png` — split-pane with a selected PRICE_MISMATCH
> - `docs/screenshots/breaks-workbench-resolved.png` — same break after override, audit row visible
> - `docs/screenshots/overview.png` — KPI strip + funnel + run history
> - `docs/screenshots/audit-timeline.png` — grouped-by-run timeline

## License

MIT — see [`LICENSE`](LICENSE). The code is free to use and adapt. The
sample data under `data/` is not redistributed (gitignored).
