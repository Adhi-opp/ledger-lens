import Link from "next/link";
import { BreakRow as BreakRowType } from "@/lib/api";
import { FlagChip, SeverityChip, StateChip } from "@/components/ui/Badge";
import { fmtNum, fmtTs } from "@/lib/format";

export function BreakListRow({
  row,
  selected,
  href,
}: {
  row: BreakRowType;
  selected: boolean;
  href: string;
}) {
  const d = row.details as Record<string, string | null>;
  const txId = d.external_tx_id ?? d.internal_tx_id ?? "—";
  const symbol = d.symbol ?? "—";
  const delta = d.amount_delta ? parseFloat(d.amount_delta) : null;

  return (
    <Link
      href={href}
      className={`flex flex-col gap-1 border-b border-[color:var(--border)] px-3 py-2 transition ${
        selected
          ? "bg-[color:var(--surface-2)] border-l-2 border-l-[color:var(--accent)]"
          : "hover:bg-[color:var(--surface-2)]/60 border-l-2 border-l-transparent"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <FlagChip flag={row.flag} />
          <SeverityChip severity={row.severity} />
        </div>
        <StateChip state={row.state} />
      </div>

      <div className="flex items-center justify-between gap-3 mt-1">
        <div className="flex items-center gap-2 min-w-0">
          <span className="mono text-[11px] text-[color:var(--muted)] shrink-0">
            {txId}
          </span>
          <span className="mono text-[12px] text-[color:var(--foreground)] truncate">
            {symbol}
          </span>
        </div>
        {delta !== null ? (
          <span
            className={`mono text-[11px] tabular-nums shrink-0 ${
              delta > 0
                ? "text-[color:var(--positive)]"
                : "text-[color:var(--danger)]"
            }`}
          >
            {delta > 0 ? "+" : ""}
            {fmtNum(delta, 2)}
          </span>
        ) : (
          <span className="text-[10px] text-[color:var(--muted)] shrink-0">
            —
          </span>
        )}
      </div>

      <div className="mono text-[9px] text-[color:var(--muted)]">
        {fmtTs(row.created_at)}
      </div>
    </Link>
  );
}
