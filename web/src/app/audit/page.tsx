import Link from "next/link";
import { listAuditEvents, listRuns, AuditEvent } from "@/lib/api";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { fmtInt, fmtPct, fmtShortId, fmtTs } from "@/lib/format";

type SP = Promise<{
  run_id?: string;
  actor?: string;
  entity?: string;
}>;

const ENTITY_FILTERS = [
  { value: "", label: "All" },
  { value: "reconciliation_break", label: "Break" },
  { value: "broker_executions", label: "Broker" },
  { value: "internal_ledger_entries", label: "Ledger" },
] as const;

export default async function AuditPage({ searchParams }: { searchParams: SP }) {
  const sp = await searchParams;
  let events: AuditEvent[] = [];
  let runs: Awaited<ReturnType<typeof listRuns>> = [];
  let error: string | null = null;

  try {
    [events, runs] = await Promise.all([
      listAuditEvents({
        run_id: sp.run_id,
        entity_type: sp.entity || undefined,
        actor_contains: sp.actor,
        limit: 200,
      }),
      listRuns(20),
    ]);
  } catch (err) {
    error = (err as Error).message;
  }

  if (error) {
    return (
      <div className="p-6">
        <Card className="p-4">
          <div className="text-xs uppercase tracking-widest text-[color:var(--muted)]">
            API unreachable
          </div>
          <p className="mt-2 text-sm text-[color:var(--danger)]">{error}</p>
        </Card>
      </div>
    );
  }

  // Aggregate counters for the top KPI strip
  const humanEvents = events.filter((e) => e.actor_kind === "HUMAN");
  const systemEvents = events.filter((e) => e.actor_kind === "SYSTEM");
  const overrideEvents = events.filter(
    (e) => e.new_state === "RESOLVED_OVERRIDE"
  );
  const distinctEntities = new Set(events.map((e) => e.entity_id ?? "")).size;

  // Group events by reconciliation run when known.
  const groups = new Map<string, AuditEvent[]>();
  const orphans: AuditEvent[] = [];
  for (const e of events) {
    const key = e.resolved_run_id ?? "";
    if (!key) {
      orphans.push(e);
    } else {
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key)!.push(e);
    }
  }
  const orderedRunIds = runs.map((r) => r.run_id).filter((id) => groups.has(id));
  for (const id of groups.keys()) {
    if (!orderedRunIds.includes(id)) orderedRunIds.push(id);
  }

  function makeHref(patch: Record<string, string | undefined>): string {
    const params = new URLSearchParams();
    const next = { ...sp, ...patch };
    if (next.run_id) params.set("run_id", next.run_id);
    if (next.entity) params.set("entity", next.entity);
    if (next.actor) params.set("actor", next.actor);
    const qs = params.toString();
    return qs ? `/audit?${qs}` : "/audit";
  }

  return (
    <div className="flex flex-col">
      {/* Compliance KPI strip + permanence proof */}
      <div className="grid grid-cols-2 border-b border-[color:var(--border)] bg-[color:var(--surface)] md:grid-cols-5">
        <KpiCell
          label="Events in scope"
          value={fmtInt(events.length)}
          hint={`across ${distinctEntities} entit${distinctEntities === 1 ? "y" : "ies"}`}
        />
        <KpiCell
          label="Human overrides"
          value={fmtInt(overrideEvents.length)}
          hint={
            events.length > 0
              ? `${fmtPct(overrideEvents.length / events.length, 1)} of activity`
              : ""
          }
          tone={overrideEvents.length > 0 ? "warning" : "default"}
        />
        <KpiCell
          label="System actions"
          value={fmtInt(systemEvents.length)}
          hint={
            events.length > 0
              ? `${fmtPct(systemEvents.length / events.length, 1)} automated`
              : ""
          }
        />
        <KpiCell
          label="Distinct actors"
          value={fmtInt(new Set(events.map((e) => e.actor)).size)}
        />
        <ImmutabilityProof />
      </div>

      {/* Filter strip */}
      <div className="flex flex-wrap items-center gap-3 border-b border-[color:var(--border)] bg-[color:var(--surface)] px-4 py-2.5">
        <div className="flex items-center gap-1.5">
          <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
            Entity
          </span>
          <div className="flex overflow-hidden rounded-sm border border-[color:var(--border-strong)]">
            {ENTITY_FILTERS.map((f) => {
              const active = (sp.entity ?? "") === f.value;
              return (
                <Link
                  key={f.value}
                  href={makeHref({ entity: f.value || undefined })}
                  className={`px-2 py-1 text-[10px] uppercase tracking-wider border-l border-[color:var(--border-strong)] first:border-l-0 ${
                    active
                      ? "bg-[color:var(--accent)] text-[color:var(--accent-fg)]"
                      : "bg-[color:var(--surface-2)] text-[color:var(--muted-strong)] hover:text-[color:var(--foreground)]"
                  }`}
                >
                  {f.label}
                </Link>
              );
            })}
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
            Run
          </span>
          <div className="flex overflow-hidden rounded-sm border border-[color:var(--border-strong)]">
            <Link
              href={makeHref({ run_id: undefined })}
              className={`px-2 py-1 text-[10px] uppercase tracking-wider ${
                !sp.run_id
                  ? "bg-[color:var(--accent)] text-[color:var(--accent-fg)]"
                  : "bg-[color:var(--surface-2)] text-[color:var(--muted-strong)] hover:text-[color:var(--foreground)]"
              }`}
            >
              All
            </Link>
            {runs.slice(0, 5).map((r) => {
              const active = sp.run_id === r.run_id;
              return (
                <Link
                  key={r.run_id}
                  href={makeHref({ run_id: r.run_id })}
                  className={`mono px-2 py-1 text-[10px] border-l border-[color:var(--border-strong)] ${
                    active
                      ? "bg-[color:var(--accent)] text-[color:var(--accent-fg)]"
                      : "bg-[color:var(--surface-2)] text-[color:var(--muted-strong)] hover:text-[color:var(--foreground)]"
                  }`}
                >
                  {fmtShortId(r.run_id)}
                </Link>
              );
            })}
          </div>
        </div>

        <form className="flex items-center gap-1.5" action="/audit">
          {sp.entity ? <input type="hidden" name="entity" value={sp.entity} /> : null}
          {sp.run_id ? <input type="hidden" name="run_id" value={sp.run_id} /> : null}
          <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
            Actor
          </span>
          <input
            name="actor"
            defaultValue={sp.actor ?? ""}
            placeholder="ops.analyst…"
            className="rounded-sm border border-[color:var(--border-strong)] bg-[color:var(--surface-2)] px-2 py-1 mono text-[11px] outline-none focus:border-[color:var(--border-emphasis)]"
          />
        </form>

        <div className="ml-auto mono text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
          showing {Math.min(events.length, 200)} of latest events
        </div>
      </div>

      <div className="flex-1 overflow-auto p-4">
        {events.length === 0 ? (
          <Card className="p-6 text-center">
            <p className="text-xs uppercase tracking-widest text-[color:var(--muted)]">
              No audit events for current filters.
            </p>
          </Card>
        ) : (
          <div className="space-y-4">
            {orderedRunIds.map((runId) => {
              const groupEvents = groups.get(runId) ?? [];
              const run = runs.find((r) => r.run_id === runId);
              return (
                <RunGroup
                  key={runId}
                  runId={runId}
                  runLabel={run?.source_name ?? "Unknown source"}
                  runStartedAt={run?.started_at ?? null}
                  events={groupEvents}
                />
              );
            })}
            {orphans.length > 0 ? (
              <RunGroup
                key="__orphans"
                runId={null}
                runLabel="Unscoped events"
                runStartedAt={null}
                events={orphans}
              />
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}

function KpiCell({
  label,
  value,
  hint,
  tone = "default",
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "default" | "positive" | "warning" | "danger";
}) {
  const toneClass =
    tone === "positive"
      ? "text-[color:var(--positive)]"
      : tone === "warning"
      ? "text-[color:var(--warning)]"
      : tone === "danger"
      ? "text-[color:var(--danger)]"
      : "text-[color:var(--foreground)]";
  return (
    <div className="flex flex-col gap-1 border-r border-[color:var(--border)] px-4 py-3 last:border-r-0">
      <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
        {label}
      </span>
      <span className={`mono text-lg font-semibold leading-tight ${toneClass}`}>
        {value}
      </span>
      {hint ? (
        <span className="text-[10px] text-[color:var(--muted)]">{hint}</span>
      ) : null}
    </div>
  );
}

function ImmutabilityProof() {
  return (
    <div className="flex flex-col justify-center gap-1.5 border-r border-[color:var(--border)] px-4 py-3 last:border-r-0">
      <div className="flex items-center gap-1.5">
        <span className="h-1.5 w-1.5 rounded-full bg-[color:var(--positive)]" />
        <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
          Log integrity
        </span>
      </div>
      <span className="mono text-[11px] font-semibold text-[color:var(--positive)]">
        APPEND-ONLY
      </span>
      <span className="text-[10px] leading-snug text-[color:var(--muted)]">
        <code className="mono">audit_log</code> rejects UPDATE/DELETE at the DB
        via <code className="mono">BEFORE</code> triggers.
      </span>
    </div>
  );
}

function RunGroup({
  runId,
  runLabel,
  runStartedAt,
  events,
}: {
  runId: string | null;
  runLabel: string;
  runStartedAt: string | null;
  events: AuditEvent[];
}) {
  const humanCount = events.filter((e) => e.actor_kind === "HUMAN").length;
  const systemCount = events.filter((e) => e.actor_kind === "SYSTEM").length;
  const overrideCount = events.filter(
    (e) => e.new_state === "RESOLVED_OVERRIDE"
  ).length;
  const entityCount = new Set(events.map((e) => e.entity_id ?? "")).size;

  return (
    <Card>
      <div className="sticky top-0 z-10 border-b border-[color:var(--border)] bg-[color:var(--surface-2)]">
        <div className="flex items-center justify-between gap-3 px-4 py-2">
          <div className="flex items-center gap-2 min-w-0">
            <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
              Run
            </span>
            {runId ? (
              <Link
                href={`/breaks?selected=`}
                className="mono text-[11px] text-[color:var(--foreground)] hover:underline"
              >
                {fmtShortId(runId, 16)}
              </Link>
            ) : (
              <span className="mono text-[11px] text-[color:var(--muted)]">—</span>
            )}
            <span className="text-[11px] text-[color:var(--muted-strong)]">·</span>
            <span className="text-[11px] text-[color:var(--muted-strong)] truncate">
              {runLabel}
            </span>
            {runStartedAt ? (
              <span className="mono text-[10px] text-[color:var(--muted)]">
                {fmtTs(runStartedAt)}
              </span>
            ) : null}
          </div>
          <div className="flex items-center gap-3 text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
            <span className="mono">{events.length} events</span>
            <span className="mono">{entityCount} entities</span>
            {humanCount > 0 ? (
              <span className="mono text-[color:var(--warning)]">
                {humanCount} human
              </span>
            ) : null}
            {systemCount > 0 ? (
              <span className="mono">{systemCount} system</span>
            ) : null}
            {overrideCount > 0 ? (
              <Badge tone="info" dot>
                {overrideCount} override{overrideCount === 1 ? "" : "s"}
              </Badge>
            ) : null}
          </div>
        </div>
      </div>

      <ol className="divide-y divide-[color:var(--border)]">
        {events.map((e) => {
          const isHuman = e.actor_kind === "HUMAN";
          const isOverride = e.new_state === "RESOLVED_OVERRIDE";
          return (
            <li
              key={e.audit_id}
              className={`grid grid-cols-[110px_72px_1fr_auto] gap-3 px-4 py-2 border-l-2 ${
                isOverride
                  ? "border-l-[color:var(--info)] bg-[color:var(--info-bg)]/40"
                  : isHuman
                  ? "border-l-[color:var(--warning)]"
                  : "border-l-transparent"
              }`}
            >
              <div className="mono text-[10px] text-[color:var(--muted)] pt-0.5 leading-snug">
                {fmtTs(e.created_at)}
              </div>

              <div className="pt-0.5">
                <Badge tone={isHuman ? "warning" : "info"} dot>
                  {e.actor_kind ?? "—"}
                </Badge>
              </div>

              <div className="min-w-0 leading-tight">
                <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                  <span className="mono text-[11px] text-[color:var(--foreground)]">
                    {e.actor}
                  </span>
                  <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
                    {e.entity_type}
                  </span>
                  {e.entity_id ? (
                    <span className="mono text-[10px] text-[color:var(--muted)]">
                      {fmtShortId(e.entity_id, 8)}
                    </span>
                  ) : null}
                </div>
                <div className="mt-0.5 flex items-center gap-1.5 text-[11px]">
                  <span className="mono text-[color:var(--muted)]">
                    {e.previous_state ?? "—"}
                  </span>
                  <span className="text-[color:var(--muted)]">→</span>
                  <span
                    className={`mono font-semibold ${
                      isOverride
                        ? "text-[color:var(--info)]"
                        : "text-[color:var(--foreground)]"
                    }`}
                  >
                    {e.new_state}
                  </span>
                </div>
                {e.justification && isHuman ? (
                  <p className="mt-0.5 text-[11px] italic text-[color:var(--muted-strong)]">
                    “{e.justification}”
                  </p>
                ) : null}
              </div>

              <div className="text-right pt-0.5">
                {e.entity_type === "reconciliation_break" && e.entity_id ? (
                  <Link
                    href={`/breaks?selected=${e.entity_id}`}
                    className="text-[10px] uppercase tracking-widest text-[color:var(--info)] hover:underline"
                  >
                    Open →
                  </Link>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
