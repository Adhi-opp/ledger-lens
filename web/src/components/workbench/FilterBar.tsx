import Link from "next/link";

const FLAGS = ["ALL", "PRICE_MISMATCH", "ORPHAN_TX", "STALE_VALUATION"] as const;
const STATES = ["UNRECONCILED", "RESOLVED_OVERRIDE"] as const;

function buildQuery(current: { flag?: string; state?: string; selected?: string }, patch: Partial<typeof current>) {
  const merged = { ...current, ...patch };
  const params = new URLSearchParams();
  if (merged.flag && merged.flag !== "ALL") params.set("flag", merged.flag);
  if (merged.state) params.set("state", merged.state);
  // Clear selection when filters change to avoid showing a row not in the new list.
  if (patch.flag !== undefined || patch.state !== undefined) {
    // do not propagate selected
  } else if (merged.selected) {
    params.set("selected", merged.selected);
  }
  return params.toString();
}

export function WorkbenchFilterBar({
  flag,
  state,
  selected,
  totalCount,
}: {
  flag?: string;
  state?: string;
  selected?: string;
  totalCount: number;
}) {
  const current = { flag, state, selected };
  const activeFlag = flag ?? "ALL";
  const activeState = state ?? "UNRECONCILED";

  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-[color:var(--border)] bg-[color:var(--surface)] px-3 py-2">
      <div className="flex items-center gap-1.5">
        <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
          Flag
        </span>
        <div className="flex overflow-hidden rounded-sm border border-[color:var(--border-strong)]">
          {FLAGS.map((f) => {
            const active = activeFlag === f;
            return (
              <Link
                key={f}
                href={`/breaks?${buildQuery(current, { flag: f })}`}
                className={`px-2 py-1 text-[10px] uppercase tracking-wider border-l border-[color:var(--border-strong)] first:border-l-0 transition ${
                  active
                    ? "bg-[color:var(--accent)] text-[color:var(--accent-fg)]"
                    : "bg-[color:var(--surface-2)] text-[color:var(--muted-strong)] hover:text-[color:var(--foreground)]"
                }`}
              >
                {f.replaceAll("_", " ")}
              </Link>
            );
          })}
        </div>
      </div>

      <div className="flex items-center gap-1.5">
        <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
          State
        </span>
        <div className="flex overflow-hidden rounded-sm border border-[color:var(--border-strong)]">
          {STATES.map((s) => {
            const active = activeState === s;
            return (
              <Link
                key={s}
                href={`/breaks?${buildQuery(current, { state: s })}`}
                className={`px-2 py-1 text-[10px] uppercase tracking-wider border-l border-[color:var(--border-strong)] first:border-l-0 transition ${
                  active
                    ? "bg-[color:var(--accent)] text-[color:var(--accent-fg)]"
                    : "bg-[color:var(--surface-2)] text-[color:var(--muted-strong)] hover:text-[color:var(--foreground)]"
                }`}
              >
                {s.replaceAll("_", " ")}
              </Link>
            );
          })}
        </div>
      </div>

      <div className="ml-auto mono text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
        {totalCount} {totalCount === 1 ? "break" : "breaks"} in scope
      </div>
    </div>
  );
}
