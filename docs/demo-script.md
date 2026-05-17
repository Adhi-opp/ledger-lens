# LedgerLens — 75-second demo script

Read this aloud while screen-recording. Targets a 60–90 second Loom. The order
mirrors a real ops shift: trades come in → reconciliation runs → analyst works
the break queue → audit trail proves what happened.

## Pre-recording setup (do once, not on camera)

1. `docker compose up -d --build` — Postgres + API on 8000
2. `cd web && npm run dev` — workbench on 3000
3. Already-ingested data should be present from earlier smoke test. If not:
   - Synthesize ledger: `python scripts/synthesize_subledger.py --input data/tradebook-FO.csv --out data/synthesized-ledger-FO.json --ground-truth data/ground-truth-FO.json --seed 42`
   - Ingest broker file via `http://localhost:8000/docs` → `POST /ingestion/zerodha-tradebook`
   - Ingest synth ledger via `http://localhost:8000/docs` → `POST /ingestion/internal-ledger`
   - Run reconciliation via `http://localhost:8000/docs` → `POST /reconciliation/runs`
4. Browser zoom: 100%. Window: 1440×900. Chrome incognito (no extensions).
5. Have these tabs ready:
   - Tab 1: `http://localhost:3000/` (overview)
   - Tab 2: `http://localhost:3000/breaks` (workbench)
   - Tab 3: `http://localhost:8000/docs` (Swagger, for the ingestion shot)

## Recording (start here)

### 0:00 — 0:08 · The hook (overview page)

> "LedgerLens is a trade reconciliation and break-management workbench. It
> takes a broker file and an internal ledger, matches them in two passes, and
> routes the deltas to an analyst queue with a full audit trail."

**Show:** Overview page. Point at the KPI strip — *"95.87% STP on 1,103 real
NIFTY F&O trades, 46 breaks routed to the DLQ."*

### 0:08 — 0:18 · Where the data comes from (Swagger)

> "Ingestion is API-first. Swagger's auto-generated upload widget is the
> simplest way to drop a Zerodha tradebook and a sub-ledger JSON."

**Show:** Switch to `localhost:8000/docs`. Scroll to
`/ingestion/zerodha-tradebook`. Briefly click "Try it out" → don't actually
upload — just show the file picker exists. Then click on
`/reconciliation/runs` to show the POST that produces the matched/break
counts.

### 0:18 — 0:33 · Reconciliation runs in passes

> "Pass 1 is deterministic — exact match on transaction id, symbol, quantity,
> amount. Pass 2 is fuzzy — time-windowed within 5 seconds, price tolerance
> 2 basis points. Anything that survives both passes is a break."

**Show:** Back to overview. Point at the funnel: *"Pass 1 caught 1,008. Pass
2 caught another 60 with within-tolerance drift. 46 didn't survive."*

### 0:33 — 0:55 · The hero — break workbench

> "Click into the workbench. Left pane is the break queue, right is the
> investigation panel. Pick a PRICE_MISMATCH."

**Show:** `/breaks`. Click a PRICE_MISMATCH row. Right panel slides into
focus. Point at:

- The flag + severity chips
- The "Suggested action" banner — *"the engine tells the analyst what kind of
  follow-up this break needs"*
- The side-by-side diff — *"broker price 280.10, ledger price 279.40. The
  amount delta lights up red because they don't agree."*
- The price Δ in basis points in the header

### 0:55 — 1:10 · Override with audit

> "If the analyst confirms the delta is a clearing-fee adjustment, they
> override the break with a justification. The justification is
> mandatory — 12-character minimum, enforced at the API."

**Show:** Scroll to the override form. Type:

```text
Clearing fee tolerance variance — confirmed against Zerodha contract note
```

Click "Resolve via override".

> "State flips to RESOLVED_OVERRIDE. A new audit row is written — actor,
> timestamp, before/after state, the justification verbatim. The audit_log
> table has database triggers that reject UPDATE and DELETE, so nothing here
> can be silently rewritten."

**Show:** Scroll down. The new audit event appears in the timeline at the
bottom.

### 1:10 — 1:20 · The audit page closes the loop

> "Every state transition — system or human — lands here, grouped by
> reconciliation run, filterable by actor."

**Show:** Click "Audit log" in the sidebar. Filter actor: `ops`. Point at the
event that was just written.

### 1:20 — 1:25 · Close

> "LedgerLens is the system that produces clean data, not the dashboard that
> sits on top of it. Code's on GitHub."

**End frame:** Workbench tab with the resolved break still visible.

## Notes for the recorder

- Don't mention "FastAPI", "Next.js", "Postgres" on camera. The code reveals
  itself; the recording is for the business audience.
- If the cursor moves too fast for the viewer, slow down on the diff panel —
  that's the visual that sells the project.
- Record in one take. Edit only to trim leading/trailing dead air.
- Mute notifications. Mute Slack. Mute Discord.

## Hard "do not say" list

- "Real-time" — it's batch
- "Production-grade" — it's a portfolio project
- "AI-powered" — it isn't
- "Bank-grade" — overclaim
