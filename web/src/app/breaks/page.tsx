import { listBreaks } from "@/lib/api";
import { BreakListRow } from "@/components/workbench/BreakRow";
import { WorkbenchFilterBar } from "@/components/workbench/FilterBar";
import { DetailPanel } from "@/components/workbench/DetailPanel";
import { WorkbenchKeyboard } from "@/components/workbench/WorkbenchKeyboard";

type SP = Promise<{ flag?: string; state?: string; selected?: string }>;

export default async function BreaksWorkbench({
  searchParams,
}: {
  searchParams: SP;
}) {
  const sp = await searchParams;
  const flag = sp.flag && sp.flag !== "ALL" ? sp.flag : undefined;
  const state = sp.state ?? "UNRECONCILED";
  const selected = sp.selected;

  const breaks = await listBreaks({ flag, state, limit: 500 });

  // Default selection: first in the list, if nothing is explicitly selected.
  const effectiveSelected =
    selected ?? (breaks.length > 0 ? breaks[0].break_id : undefined);

  function rowHref(breakId: string) {
    const params = new URLSearchParams();
    if (flag) params.set("flag", flag);
    if (state) params.set("state", state);
    params.set("selected", breakId);
    return `/breaks?${params.toString()}`;
  }

  // Prefix used by the keyboard nav to build target URLs. We strip the
  // selected= param off because the nav appends the target id.
  const navPrefix = (() => {
    const params = new URLSearchParams();
    if (flag) params.set("flag", flag);
    if (state) params.set("state", state);
    params.set("selected", ""); // placeholder slot
    return `/breaks?${params.toString().replace(/=$/, "=")}`;
  })();

  return (
    <div className="flex h-[calc(100vh-2.5rem)] flex-col overflow-hidden">
      <WorkbenchFilterBar
        flag={flag}
        state={state}
        selected={effectiveSelected}
        totalCount={breaks.length}
      />

      <div className="flex flex-1 overflow-hidden">
        {/* Master pane */}
        <div className="flex w-[360px] shrink-0 flex-col overflow-hidden border-r border-[color:var(--border)]">
          <div className="flex items-center justify-between border-b border-[color:var(--border)] bg-[color:var(--surface-2)] px-3 py-2">
            <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
              Break queue
            </span>
            <span className="mono text-[10px] text-[color:var(--muted)]">
              {breaks.length}
            </span>
          </div>
          <div className="flex-1 overflow-y-auto">
            {breaks.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
                <span className="text-[10px] uppercase tracking-widest text-[color:var(--muted)]">
                  Queue empty
                </span>
                <p className="text-xs text-[color:var(--muted-strong)]">
                  No breaks match the current filters.
                </p>
              </div>
            ) : (
              breaks.map((row) => (
                <BreakListRow
                  key={row.break_id}
                  row={row}
                  selected={row.break_id === effectiveSelected}
                  href={rowHref(row.break_id)}
                />
              ))
            )}
          </div>
        </div>

        {/* Detail pane */}
        <div className="flex-1 overflow-hidden bg-[color:var(--background)]">
          {effectiveSelected ? (
            <DetailPanel breakId={effectiveSelected} />
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
              <span className="text-[10px] uppercase tracking-widest text-[color:var(--muted)]">
                No break selected
              </span>
              <p className="text-xs text-[color:var(--muted-strong)]">
                Select a row from the queue, or press{" "}
                <kbd className="mono rounded-sm border border-[color:var(--border-strong)] bg-[color:var(--surface-2)] px-1 text-[10px]">
                  j
                </kbd>{" "}
                to jump to the first.
              </p>
            </div>
          )}
        </div>
      </div>

      <WorkbenchKeyboard
        breakIds={breaks.map((b) => b.break_id)}
        selectedId={effectiveSelected}
        hrefBuilder={navPrefix}
      />
    </div>
  );
}
