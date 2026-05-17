"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

/**
 * Wires keyboard shortcuts into the workbench:
 *   j / ↓  next break
 *   k / ↑  previous break
 *   o      focus the override justification field
 *   ?      toggle the help sheet
 *   Esc    close the help sheet
 *
 * Holds no state of its own besides the help-sheet toggle. Navigation goes
 * through router.push so URL-state selection stays the single source of truth.
 */
export function WorkbenchKeyboard({
  breakIds,
  selectedId,
  hrefBuilder,
}: {
  breakIds: string[];
  selectedId?: string;
  /**
   * Serialized as `prefix + breakId`. We pass the prefix (which encodes filters)
   * from the server so the client doesn't need to know how to build URLs.
   */
  hrefBuilder: string;
}) {
  const router = useRouter();
  const [helpOpen, setHelpOpen] = useState(false);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      // Don't hijack keys while typing in inputs / textareas
      const tag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") {
        if (e.key === "Escape") {
          (e.target as HTMLElement).blur();
        }
        return;
      }

      if (e.key === "?" || (e.shiftKey && e.key === "/")) {
        e.preventDefault();
        setHelpOpen((h) => !h);
        return;
      }
      if (e.key === "Escape") {
        setHelpOpen(false);
        return;
      }

      if (breakIds.length === 0) return;
      const currentIdx = selectedId
        ? breakIds.indexOf(selectedId)
        : -1;

      const goTo = (idx: number) => {
        const clamped = Math.max(0, Math.min(breakIds.length - 1, idx));
        const target = breakIds[clamped];
        if (target) router.push(`${hrefBuilder}${target}`);
      };

      if (e.key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        goTo(currentIdx < 0 ? 0 : currentIdx + 1);
      } else if (e.key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        goTo(currentIdx < 0 ? 0 : currentIdx - 1);
      } else if (e.key === "o") {
        e.preventDefault();
        const ta = document.querySelector<HTMLTextAreaElement>(
          "textarea[name='justification'], textarea"
        );
        ta?.focus();
      } else if (e.key === "g") {
        // Two-key chord: g g → scroll to top of queue
        const handler = (ee: KeyboardEvent) => {
          if (ee.key === "g") {
            window.scrollTo({ top: 0 });
          }
          window.removeEventListener("keydown", handler);
        };
        window.addEventListener("keydown", handler, { once: true });
      }
    }

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [breakIds, selectedId, hrefBuilder, router]);

  return (
    <>
      {/* Help affordance — small chip at bottom-right of the workbench */}
      <button
        type="button"
        onClick={() => setHelpOpen((h) => !h)}
        className="pointer-events-auto fixed bottom-3 right-4 z-40 flex items-center gap-1.5 rounded-sm border border-[color:var(--border-strong)] bg-[color:var(--surface-2)] px-2 py-1 text-[10px] uppercase tracking-widest text-[color:var(--muted-strong)] hover:text-[color:var(--foreground)]"
        aria-label="Keyboard shortcuts"
      >
        <kbd className="mono rounded-sm border border-[color:var(--border-strong)] bg-[color:var(--surface)] px-1 text-[9px]">
          ?
        </kbd>
        Shortcuts
      </button>

      {helpOpen ? (
        <div
          role="dialog"
          aria-label="Keyboard shortcuts"
          className="fixed bottom-12 right-4 z-50 w-72 rounded-sm border border-[color:var(--border-emphasis)] bg-[color:var(--surface)] shadow-xl"
        >
          <div className="flex items-center justify-between border-b border-[color:var(--border)] px-3 py-2">
            <span className="text-[10px] uppercase tracking-widest text-[color:var(--muted)]">
              Keyboard
            </span>
            <button
              type="button"
              onClick={() => setHelpOpen(false)}
              className="text-[10px] uppercase tracking-widest text-[color:var(--muted)] hover:text-[color:var(--foreground)]"
            >
              Esc
            </button>
          </div>
          <div className="divide-y divide-[color:var(--border)] text-[11px]">
            <Shortcut keys={["j", "↓"]} label="Next break" />
            <Shortcut keys={["k", "↑"]} label="Previous break" />
            <Shortcut keys={["o"]} label="Focus override justification" />
            <Shortcut keys={["g", "g"]} label="Scroll queue to top" />
            <Shortcut keys={["?"]} label="Toggle this sheet" />
          </div>
        </div>
      ) : null}
    </>
  );
}

function Shortcut({ keys, label }: { keys: string[]; label: string }) {
  return (
    <div className="flex items-center justify-between gap-3 px-3 py-1.5">
      <span className="text-[color:var(--muted-strong)]">{label}</span>
      <span className="flex items-center gap-1">
        {keys.map((k, i) => (
          <kbd
            key={i}
            className="mono rounded-sm border border-[color:var(--border-strong)] bg-[color:var(--surface-2)] px-1.5 py-0.5 text-[10px] text-[color:var(--foreground)]"
          >
            {k}
          </kbd>
        ))}
      </span>
    </div>
  );
}
