import { getBreakDetail } from "@/lib/api";
import { FlagChip, SeverityChip, StateChip } from "@/components/ui/Badge";
import { OverrideForm } from "@/components/OverrideForm";
import { fmtBps, fmtNum, fmtShortId, fmtTs } from "@/lib/format";

type SideRow = { label: string; value: string; muted?: boolean; diff?: boolean };

export async function DetailPanel({ breakId }: { breakId: string }) {
  let detail;
  try {
    detail = await getBreakDetail(breakId);
  } catch {
    return (
      <div className="flex h-full items-center justify-center p-6">
        <div className="text-center">
          <div className="text-xs uppercase tracking-widest text-[color:var(--muted)]">
            Break not found
          </div>
          <p className="mt-2 text-sm text-[color:var(--muted-strong)]">
            The selected break id does not exist or has been removed.
          </p>
        </div>
      </div>
    );
  }

  const { break: b, broker, ledger, audit_trail } = detail;
  const d = b.details as Record<string, string | null>;

  const priceDeltaBps =
    broker && ledger ? fmtBps(broker.price, ledger.booked_price) : "—";

  const brokerRows: SideRow[] = broker
    ? [
        { label: "Tx id", value: broker.external_tx_id },
        { label: "Symbol", value: broker.symbol },
        { label: "Underlying", value: broker.underlying ?? "—", muted: true },
        { label: "Instrument", value: broker.instrument_type, muted: true },
        { label: "Expiry", value: broker.expiry ?? "—", muted: true },
        { label: "Strike", value: broker.strike ?? "—", muted: true },
        { label: "Lot", value: String(broker.lot_size), muted: true },
        { label: "Side", value: broker.side },
        { label: "Quantity", value: fmtNum(broker.quantity, 0) },
        {
          label: "Price",
          value: fmtNum(broker.price, 2),
          diff: ledger != null && ledger.booked_price !== broker.price,
        },
        {
          label: "Amount",
          value: fmtNum(broker.gross_amount, 2),
          diff:
            ledger != null && ledger.booked_amount !== broker.gross_amount,
        },
        { label: "Execution ts", value: fmtTs(broker.execution_ts), muted: true },
        { label: "Counterparty", value: broker.counterparty_code },
        { label: "Segment", value: broker.segment ?? "—", muted: true },
      ]
    : [];

  const ledgerRows: SideRow[] = ledger
    ? [
        { label: "Tx id", value: ledger.internal_tx_id },
        { label: "Symbol", value: ledger.symbol },
        { label: "Underlying", value: ledger.underlying ?? "—", muted: true },
        { label: "Instrument", value: ledger.instrument_type, muted: true },
        { label: "Expiry", value: ledger.expiry ?? "—", muted: true },
        { label: "Strike", value: ledger.strike ?? "—", muted: true },
        { label: "Lot", value: String(ledger.lot_size), muted: true },
        { label: "Side", value: ledger.side },
        { label: "Quantity", value: fmtNum(ledger.quantity, 0) },
        {
          label: "Price",
          value: fmtNum(ledger.booked_price, 2),
          diff: broker != null && broker.price !== ledger.booked_price,
        },
        {
          label: "Amount",
          value: fmtNum(ledger.booked_amount, 2),
          diff:
            broker != null && broker.gross_amount !== ledger.booked_amount,
        },
        { label: "Booked ts", value: fmtTs(ledger.booked_ts), muted: true },
        { label: "Counterparty", value: ledger.counterparty_code },
        { label: "Book", value: ledger.book ?? "—", muted: true },
      ]
    : [];

  return (
    <div className="flex h-full flex-col overflow-hidden">
      {/* Header strip — identity + classification */}
      <div className="flex flex-col gap-2 border-b border-[color:var(--border)] bg-[color:var(--surface)] px-4 py-3">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-[10px] uppercase tracking-widest text-[color:var(--muted)]">
              Break
            </span>
            <span className="mono text-[12px] font-semibold">
              {fmtShortId(b.break_id, 16)}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <FlagChip flag={b.flag} />
            <SeverityChip severity={b.severity} />
            <StateChip state={b.state} />
          </div>
        </div>

        {broker && ledger ? (
          <div className="flex items-center gap-4 text-[11px]">
            <span className="text-[color:var(--muted)]">
              Tx{" "}
              <span className="mono text-[color:var(--foreground)]">
                {broker.external_tx_id}
              </span>{" "}
              · {broker.symbol}
            </span>
            <span className="text-[color:var(--muted)]">
              Price Δ{" "}
              <span
                className={`mono font-semibold ${
                  parseFloat(priceDeltaBps) > 0
                    ? "text-[color:var(--positive)]"
                    : "text-[color:var(--danger)]"
                }`}
              >
                {priceDeltaBps}
              </span>
            </span>
            {d.amount_delta ? (
              <span className="text-[color:var(--muted)]">
                Amount Δ{" "}
                <span
                  className={`mono font-semibold ${
                    parseFloat(d.amount_delta) > 0
                      ? "text-[color:var(--positive)]"
                      : "text-[color:var(--danger)]"
                  }`}
                >
                  {fmtNum(d.amount_delta, 2)}
                </span>
              </span>
            ) : null}
          </div>
        ) : null}
      </div>

      {/* Scrollable body */}
      <div className="flex-1 overflow-y-auto">
        {/* Suggested action banner */}
        <div className="border-b border-[color:var(--border)] bg-[color:var(--surface-2)] px-4 py-2.5">
          <div className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
            Suggested action
          </div>
          <div className="mt-0.5 text-[12px] text-[color:var(--foreground)]">
            {suggestedAction(b.flag, broker != null, ledger != null)}
          </div>
        </div>

        {/* Side-by-side diff */}
        <section>
          <div className="grid grid-cols-[120px_1fr_1fr] border-b border-[color:var(--border)] bg-[color:var(--surface-2)] text-[9px] font-semibold uppercase tracking-widest text-[color:var(--muted)]">
            <div className="border-r border-[color:var(--border)] px-3 py-1.5">
              Field
            </div>
            <div className="border-r border-[color:var(--border)] px-3 py-1.5">
              Broker
            </div>
            <div className="px-3 py-1.5">Ledger</div>
          </div>

          {!broker && !ledger ? (
            <div className="px-3 py-6 text-center text-xs text-[color:var(--muted)]">
              No matched rows.
            </div>
          ) : null}

          {!ledger && broker ? (
            <div className="border-b border-[color:var(--border)] bg-[color:var(--warning-bg)] px-4 py-2 text-[11px] text-[color:var(--warning)]">
              Orphan broker: no matching internal ledger entry found.
            </div>
          ) : null}

          {!broker && ledger ? (
            <div className="border-b border-[color:var(--border)] bg-[color:var(--warning-bg)] px-4 py-2 text-[11px] text-[color:var(--warning)]">
              Orphan ledger: no matching broker execution found.
            </div>
          ) : null}

          {brokerRows.map((bRow, i) => {
            const lRow = ledgerRows[i] as SideRow | undefined;
            const isDiff = bRow.diff || lRow?.diff;
            return (
              <div
                key={bRow.label}
                className={`grid grid-cols-[120px_1fr_1fr] border-b border-[color:var(--border)] text-[11px] ${
                  isDiff ? "bg-[color:var(--danger-bg)]" : ""
                }`}
              >
                <div className="border-r border-[color:var(--border)] px-3 py-1.5 text-[color:var(--muted)] uppercase tracking-wider text-[9px]">
                  {bRow.label}
                </div>
                <div
                  className={`border-r border-[color:var(--border)] px-3 py-1.5 mono ${
                    isDiff
                      ? "text-[color:var(--danger)] font-semibold"
                      : bRow.muted
                      ? "text-[color:var(--muted)]"
                      : "text-[color:var(--foreground)]"
                  }`}
                >
                  {bRow.value || "—"}
                </div>
                <div
                  className={`px-3 py-1.5 mono ${
                    isDiff
                      ? "text-[color:var(--danger)] font-semibold"
                      : lRow?.muted
                      ? "text-[color:var(--muted)]"
                      : "text-[color:var(--foreground)]"
                  }`}
                >
                  {lRow?.value ?? "—"}
                </div>
              </div>
            );
          })}

          {ledgerRows.length > brokerRows.length ? (
            <div className="px-3 py-2 text-[10px] text-[color:var(--muted)]">
              + {ledgerRows.length - brokerRows.length} additional ledger fields
            </div>
          ) : null}
        </section>

        {/* Override */}
        <section className="border-t-4 border-[color:var(--border-strong)]">
          <div className="border-b border-[color:var(--border)] bg-[color:var(--surface-2)] px-4 py-2">
            <div className="text-[10px] uppercase tracking-widest text-[color:var(--muted-strong)]">
              Compliance override
            </div>
          </div>
          <div className="p-4">
            <OverrideForm
              breakId={b.break_id}
              alreadyResolved={b.state === "RESOLVED_OVERRIDE"}
            />
          </div>
        </section>

        {/* Audit trail */}
        <section className="border-t-4 border-[color:var(--border-strong)]">
          <div className="flex items-center justify-between border-b border-[color:var(--border)] bg-[color:var(--surface-2)] px-4 py-2">
            <div className="text-[10px] uppercase tracking-widest text-[color:var(--muted-strong)]">
              Audit trail
            </div>
            <div className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
              {audit_trail.length} immutable event
              {audit_trail.length === 1 ? "" : "s"}
            </div>
          </div>

          <div className="px-4 py-3">
            {audit_trail.length === 0 ? (
              <p className="text-xs text-[color:var(--muted)]">
                No audit events yet.
              </p>
            ) : (
              <ol className="space-y-3">
                {audit_trail.map((a) => (
                  <li
                    key={a.audit_id}
                    className="border-l-2 border-[color:var(--border-strong)] pl-3"
                  >
                    <div className="flex items-center justify-between gap-2 text-[10px] text-[color:var(--muted)]">
                      <span className="mono">{fmtTs(a.created_at)}</span>
                      <span className="mono">{a.actor}</span>
                    </div>
                    <div className="mt-1 flex items-center gap-1.5 text-[11px]">
                      <span className="mono text-[color:var(--muted)]">
                        {a.previous_state ?? "—"}
                      </span>
                      <span className="text-[color:var(--muted)]">→</span>
                      <span className="mono text-[color:var(--foreground)] font-semibold">
                        {a.new_state}
                      </span>
                    </div>
                    {a.justification ? (
                      <p className="mt-1 text-[11px] text-[color:var(--muted-strong)] italic">
                        “{a.justification}”
                      </p>
                    ) : null}
                  </li>
                ))}
              </ol>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

function suggestedAction(
  flag: string,
  hasBroker: boolean,
  hasLedger: boolean
): string {
  if (flag === "PRICE_MISMATCH") {
    return "Confirm whether ledger price reflects clearing-fee, FX rounding, or settlement-cycle adjustment. Override with justification if intentional; escalate otherwise.";
  }
  if (flag === "ORPHAN_TX" && hasBroker && !hasLedger) {
    return "Broker reports a trade with no internal ledger counterpart. Verify with middle office whether the booking was missed or rejected.";
  }
  if (flag === "ORPHAN_TX" && !hasBroker && hasLedger) {
    return "Internal ledger has a phantom entry with no broker confirmation. Trace back to source booking; likely a duplicate or speculative entry.";
  }
  if (flag === "STALE_VALUATION") {
    return "Ledger valuation timestamp exceeds the staleness window. Refresh marks-to-market for accurate exposure; do not consume in risk until resolved.";
  }
  return "Investigate broker vs ledger fields below and choose appropriate resolution path.";
}
