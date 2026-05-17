import Link from "next/link";
import { listRuns } from "@/lib/api";
import { Card, CardHeader, StatTile } from "@/components/ui/Card";
import { Badge, FlagChip } from "@/components/ui/Badge";
import { fmtInt, fmtPct, fmtShortId, fmtTs } from "@/lib/format";

export default async function Home() {
  let runs;
  try {
    runs = await listRuns(20);
  } catch (err) {
    return (
      <div className="p-6">
        <Card className="p-4">
          <div className="text-xs uppercase tracking-widest text-[color:var(--muted)]">
            API unreachable
          </div>
          <p className="mt-2 text-sm text-[color:var(--danger)]">
            {(err as Error).message}
          </p>
          <p className="mt-2 text-xs text-[color:var(--muted)]">
            Start it with <code className="mono">docker compose up</code> from
            the project root.
          </p>
        </Card>
      </div>
    );
  }

  const latest = runs[0];
  const totalProcessed = runs.reduce(
    (acc, r) =>
      acc + (r.exact_match_count + r.fuzzy_match_count + r.break_count),
    0
  );
  const totalBreaks = runs.reduce((acc, r) => acc + r.break_count, 0);
  const overallStp =
    totalProcessed > 0 ? (totalProcessed - totalBreaks) / totalProcessed : 0;

  const totalRun = latest
    ? latest.exact_match_count + latest.fuzzy_match_count + latest.break_count
    : 0;

  return (
    <div className="flex flex-col">
      {/* KPI strip — single horizontal row, fewer/stronger numbers */}
      <Card className="m-4 mb-0">
        <div className="grid grid-cols-2 md:grid-cols-5">
          <StatTile
            label="Latest STP"
            value={latest ? fmtPct(latest.stp_rate, 2) : "—"}
            hint={latest ? `run ${fmtShortId(latest.run_id)}` : "no runs yet"}
            tone={
              latest && parseFloat(latest.stp_rate) >= 0.95
                ? "positive"
                : "warning"
            }
          />
          <StatTile
            label="Active breaks"
            value={latest ? fmtInt(latest.break_count) : "—"}
            hint={
              latest
                ? `${fmtInt(latest.exact_match_count + latest.fuzzy_match_count)} matched in run`
                : ""
            }
            tone={latest && latest.break_count > 0 ? "danger" : "default"}
          />
          <StatTile
            label="Pass 1 (exact)"
            value={latest ? fmtInt(latest.exact_match_count) : "—"}
            hint={
              latest && totalRun > 0
                ? fmtPct(latest.exact_match_count / totalRun, 1)
                : ""
            }
          />
          <StatTile
            label="Pass 2 (fuzzy)"
            value={latest ? fmtInt(latest.fuzzy_match_count) : "—"}
            hint={
              latest && totalRun > 0
                ? fmtPct(latest.fuzzy_match_count / totalRun, 1)
                : ""
            }
          />
          <StatTile
            label="Lifetime STP"
            value={fmtPct(overallStp, 2)}
            hint={`${fmtInt(totalProcessed)} rows · ${runs.length} run${runs.length === 1 ? "" : "s"}`}
            tone={overallStp >= 0.95 ? "positive" : "warning"}
          />
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-4 p-4 lg:grid-cols-3">
        {/* Break taxonomy — compact */}
        {latest && latest.break_breakdown ? (
          <Card className="lg:col-span-1">
            <CardHeader
              title="Break taxonomy"
              subtitle={
                <span className="mono">
                  run {fmtShortId(latest.run_id, 10)}
                </span>
              }
              right={
                <Link
                  href="/breaks"
                  className="text-[10px] uppercase tracking-widest text-[color:var(--info)] hover:underline"
                >
                  Workbench →
                </Link>
              }
            />
            <div className="divide-y divide-[color:var(--border)]">
              {Object.entries(latest.break_breakdown).map(([flag, count]) => {
                const pct = totalRun > 0 ? count / totalRun : 0;
                const ofBreaks =
                  latest.break_count > 0 ? count / latest.break_count : 0;
                return (
                  <div key={flag} className="px-4 py-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <FlagChip flag={flag} />
                      <span className="mono text-sm font-semibold">
                        {fmtInt(count)}
                      </span>
                    </div>
                    <div className="mt-2 h-1 w-full overflow-hidden rounded-sm bg-[color:var(--surface-2)]">
                      <div
                        className="h-full bg-[color:var(--accent)]"
                        style={{ width: `${ofBreaks * 100}%` }}
                      />
                    </div>
                    <div className="mt-1 flex justify-between text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
                      <span>{fmtPct(ofBreaks, 1)} of breaks</span>
                      <span>{fmtPct(pct, 2)} of run</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>
        ) : null}

        {/* Latest run timeline */}
        {latest ? (
          <Card className="lg:col-span-2">
            <CardHeader
              title="Latest reconciliation run"
              subtitle={
                <span className="flex items-center gap-2 mono">
                  {latest.file_name ?? "—"}
                  <span className="text-[color:var(--muted)]">·</span>
                  {fmtTs(latest.started_at)}
                </span>
              }
              right={
                <Badge
                  tone={
                    latest.status === "COMPLETED"
                      ? "positive"
                      : latest.status === "FAILED"
                      ? "danger"
                      : "info"
                  }
                  dot
                >
                  {latest.status}
                </Badge>
              }
            />
            <div className="px-4 py-4">
              <RunFunnel
                exact={latest.exact_match_count}
                fuzzy={latest.fuzzy_match_count}
                breaks={latest.break_count}
              />
            </div>
          </Card>
        ) : null}
      </div>

      {/* Run history table */}
      <div className="px-4 pb-4">
        <Card>
          <CardHeader
            title="Run history"
            subtitle="Most recent first · STP = (exact + fuzzy) / total"
          />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="border-b border-[color:var(--border)] bg-[color:var(--surface-2)] text-left text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
                <tr>
                  <th className="px-4 py-2 font-semibold">Run</th>
                  <th className="px-4 py-2 font-semibold">Source</th>
                  <th className="px-4 py-2 font-semibold">Started</th>
                  <th className="px-4 py-2 text-right font-semibold">Exact</th>
                  <th className="px-4 py-2 text-right font-semibold">Fuzzy</th>
                  <th className="px-4 py-2 text-right font-semibold">Breaks</th>
                  <th className="px-4 py-2 text-right font-semibold">STP</th>
                  <th className="px-4 py-2 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr
                    key={r.run_id}
                    className="border-b border-[color:var(--border)] last:border-none hover:bg-[color:var(--surface-2)]/40"
                  >
                    <td className="px-4 py-2 mono">{fmtShortId(r.run_id)}</td>
                    <td className="px-4 py-2">{r.source_name ?? "—"}</td>
                    <td className="px-4 py-2 mono text-[color:var(--muted)]">
                      {fmtTs(r.started_at)}
                    </td>
                    <td className="px-4 py-2 text-right num">
                      {fmtInt(r.exact_match_count)}
                    </td>
                    <td className="px-4 py-2 text-right num">
                      {fmtInt(r.fuzzy_match_count)}
                    </td>
                    <td className="px-4 py-2 text-right num">
                      <span
                        className={
                          r.break_count > 0 ? "text-[color:var(--danger)]" : ""
                        }
                      >
                        {fmtInt(r.break_count)}
                      </span>
                    </td>
                    <td className="px-4 py-2 text-right num font-semibold">
                      {fmtPct(r.stp_rate, 2)}
                    </td>
                    <td className="px-4 py-2">
                      <Badge
                        tone={
                          r.status === "COMPLETED"
                            ? "positive"
                            : r.status === "FAILED"
                            ? "danger"
                            : "info"
                        }
                      >
                        {r.status}
                      </Badge>
                    </td>
                  </tr>
                ))}
                {runs.length === 0 ? (
                  <tr>
                    <td
                      colSpan={8}
                      className="px-4 py-8 text-center text-sm text-[color:var(--muted)]"
                    >
                      No reconciliation runs yet.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  );
}

/**
 * Visual funnel of a single reconciliation run:
 * [ exact ─┬─ fuzzy ─┬─ breaks ]
 * Proportional bars + numeric callouts.
 */
function RunFunnel({
  exact,
  fuzzy,
  breaks,
}: {
  exact: number;
  fuzzy: number;
  breaks: number;
}) {
  const total = exact + fuzzy + breaks;
  if (total === 0) {
    return (
      <p className="text-xs text-[color:var(--muted)]">No rows in this run.</p>
    );
  }

  const segments = [
    {
      label: "Exact",
      value: exact,
      colorVar: "var(--positive)",
      bgVar: "var(--positive-bg)",
    },
    {
      label: "Fuzzy",
      value: fuzzy,
      colorVar: "var(--info)",
      bgVar: "var(--info-bg)",
    },
    {
      label: "Breaks",
      value: breaks,
      colorVar: "var(--danger)",
      bgVar: "var(--danger-bg)",
    },
  ];

  return (
    <div>
      <div className="flex h-8 w-full overflow-hidden rounded-sm border border-[color:var(--border-strong)]">
        {segments.map((s) => (
          <div
            key={s.label}
            style={{
              width: `${(s.value / total) * 100}%`,
              backgroundColor: s.bgVar,
              borderRight: "1px solid var(--border-strong)",
            }}
            className="flex items-center justify-center"
            title={`${s.label}: ${s.value}`}
          >
            <span
              className="mono text-[10px] font-semibold"
              style={{ color: s.colorVar }}
            >
              {s.value > 0 && (s.value / total) * 100 > 6
                ? fmtPct(s.value / total, 1)
                : ""}
            </span>
          </div>
        ))}
      </div>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {segments.map((s) => (
          <div
            key={s.label}
            className="border border-[color:var(--border)] px-3 py-2"
          >
            <div className="flex items-center gap-1.5">
              <span
                className="h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: s.colorVar }}
              />
              <span className="text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
                {s.label}
              </span>
            </div>
            <div className="mt-1 mono text-lg font-semibold">
              {fmtInt(s.value)}
            </div>
            <div className="text-[10px] text-[color:var(--muted)]">
              {fmtPct(s.value / total, 2)}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
