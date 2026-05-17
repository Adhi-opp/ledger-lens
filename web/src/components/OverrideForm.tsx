"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { resolveOverride } from "@/lib/api";

export function OverrideForm({
  breakId,
  alreadyResolved,
}: {
  breakId: string;
  alreadyResolved: boolean;
}) {
  const router = useRouter();
  const [actor, setActor] = useState("ops.analyst@firm.com");
  const [justification, setJustification] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (alreadyResolved) {
    return (
      <div className="rounded border border-[color:var(--info)]/30 bg-[color:var(--info)]/10 px-3 py-2 text-xs text-[color:var(--info)]">
        This break has already been resolved via override. Audit trail below.
      </div>
    );
  }

  const tooShort = justification.trim().length < 12;

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await resolveOverride(breakId, { actor, justification });
      router.refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <div>
        <label className="text-xs uppercase tracking-wide text-[color:var(--muted)]">
          Actor
        </label>
        <input
          value={actor}
          onChange={(e) => setActor(e.target.value)}
          disabled={busy}
          className="mt-1 w-full rounded border border-[color:var(--border)] bg-[color:var(--surface)] px-2 py-1.5 text-sm outline-none focus:border-[color:var(--accent)]"
          placeholder="ops.analyst@firm.com"
        />
      </div>
      <div>
        <label className="text-xs uppercase tracking-wide text-[color:var(--muted)]">
          Justification
        </label>
        <textarea
          name="justification"
          value={justification}
          onChange={(e) => setJustification(e.target.value)}
          disabled={busy}
          rows={3}
          className="mt-1 w-full rounded border border-[color:var(--border)] bg-[color:var(--surface)] px-2 py-1.5 text-sm outline-none focus:border-[color:var(--accent)]"
          placeholder="Minimum 12 non-whitespace chars. e.g. Ledger price within clearing-fee tolerance — approved by ops desk after manual confirmation."
        />
        <div
          className={`mt-1 text-[10px] ${
            tooShort ? "text-[color:var(--danger)]" : "text-[color:var(--muted)]"
          }`}
        >
          {justification.trim().length} / 12 minimum chars
        </div>
      </div>
      {error ? (
        <div className="rounded border border-[color:var(--danger)]/30 bg-[color:var(--danger)]/10 px-3 py-2 text-xs text-[color:var(--danger)]">
          {error}
        </div>
      ) : null}
      <div className="flex gap-2">
        <Button
          onClick={submit}
          disabled={busy || tooShort || !actor.trim()}
        >
          {busy ? "Submitting…" : "Resolve via override"}
        </Button>
      </div>
      <p className="text-[10px] text-[color:var(--muted)]">
        Override mutates state atomically and writes an immutable audit row
        (audit_log has BEFORE UPDATE/DELETE triggers to reject mutation).
      </p>
    </div>
  );
}
