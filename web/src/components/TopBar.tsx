import { listRuns } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { fmtInt, fmtPct, fmtShortId, fmtTs } from "@/lib/format";

/**
 * Persistent operational header. Shows the active run scope, key counters,
 * and environment markers — the equivalent of a Bloomberg function bar.
 * Renders nothing risky if the API is down (degrades to env strip only).
 */
export async function TopBar() {
  let latest: Awaited<ReturnType<typeof listRuns>>[number] | null = null;
  try {
    const runs = await listRuns(1);
    latest = runs[0] ?? null;
  } catch {
    latest = null;
  }

  const stp = latest ? parseFloat(latest.stp_rate) : null;
  const stpTone =
    stp === null ? "neutral" : stp >= 0.95 ? "positive" : "warning";

  return (
    <header className="flex h-10 items-stretch border-b border-[color:var(--border)] bg-[color:var(--surface)] text-xs">
      <div className="flex items-center gap-2 border-r border-[color:var(--border)] px-3">
        <Badge tone="info" uppercase>
          ENV · LOCAL
        </Badge>
        <Badge tone="neutral" uppercase>
          INR
        </Badge>
      </div>

      {latest ? (
        <>
          <div className="flex items-center gap-2 border-r border-[color:var(--border)] px-3">
            <span className="text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
              Run
            </span>
            <span className="mono text-[11px] text-[color:var(--foreground)]">
              {fmtShortId(latest.run_id, 12)}
            </span>
            <span className="mono text-[10px] text-[color:var(--muted)]">
              {fmtTs(latest.started_at)}
            </span>
          </div>

          <div className="flex items-center gap-2 border-r border-[color:var(--border)] px-3">
            <span className="text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
              Source
            </span>
            <span className="mono text-[11px]">{latest.source_name ?? "—"}</span>
          </div>

          <div className="ml-auto flex items-stretch text-[11px]">
            <StatPill
              label="STP"
              value={fmtPct(latest.stp_rate, 2)}
              tone={stpTone as "positive" | "warning" | "neutral"}
            />
            <StatPill
              label="MATCHED"
              value={fmtInt(
                latest.exact_match_count + latest.fuzzy_match_count
              )}
              tone="neutral"
            />
            <StatPill
              label="BREAKS"
              value={fmtInt(latest.break_count)}
              tone={latest.break_count > 0 ? "danger" : "neutral"}
            />
          </div>
        </>
      ) : (
        <div className="flex flex-1 items-center justify-end gap-2 px-3 text-[11px] text-[color:var(--muted)]">
          <span className="h-1.5 w-1.5 rounded-full bg-[color:var(--warning)]" />
          API unreachable — start docker compose
        </div>
      )}
    </header>
  );
}

function StatPill({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone: "positive" | "warning" | "danger" | "neutral";
}) {
  const valueTone = {
    positive: "text-[color:var(--positive)]",
    warning: "text-[color:var(--warning)]",
    danger: "text-[color:var(--danger)]",
    neutral: "text-[color:var(--foreground)]",
  }[tone];
  return (
    <div className="flex items-center gap-2 border-l border-[color:var(--border)] px-3">
      <span className="text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
        {label}
      </span>
      <span className={`mono text-[11px] font-semibold ${valueTone}`}>
        {value}
      </span>
    </div>
  );
}
