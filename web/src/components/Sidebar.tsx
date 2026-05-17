"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const sections: {
  label: string;
  links: { href: string; label: string; shortcut?: string }[];
}[] = [
  {
    label: "Operations",
    links: [
      { href: "/", label: "Overview", shortcut: "G O" },
      { href: "/breaks", label: "Breaks", shortcut: "G B" },
      { href: "/audit", label: "Audit log", shortcut: "G A" },
    ],
  },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="hidden w-52 shrink-0 flex-col border-r border-[color:var(--border)] bg-[color:var(--surface)] md:flex">
      <div className="flex items-center gap-2 border-b border-[color:var(--border)] px-3 py-3">
        <div className="flex h-7 w-7 items-center justify-center rounded-sm border border-[color:var(--border-strong)] bg-[color:var(--surface-2)]">
          <span className="mono text-[10px] font-bold text-[color:var(--foreground)]">
            LL
          </span>
        </div>
        <div className="leading-none">
          <div className="text-[13px] font-semibold tracking-tight">
            LedgerLens
          </div>
          <div className="mt-0.5 text-[9px] uppercase tracking-widest text-[color:var(--muted)]">
            FinOps · v0.2
          </div>
        </div>
      </div>

      {sections.map((section) => (
        <div key={section.label} className="px-2 pt-3">
          <div className="px-2 pb-1.5 text-[9px] font-semibold uppercase tracking-widest text-[color:var(--muted)]">
            {section.label}
          </div>
          {section.links.map((link) => {
            const active =
              link.href === "/"
                ? pathname === "/"
                : pathname.startsWith(link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`group flex items-center justify-between rounded-sm px-2 py-1 text-[13px] transition ${
                  active
                    ? "bg-[color:var(--surface-2)] text-[color:var(--foreground)]"
                    : "text-[color:var(--muted-strong)] hover:bg-[color:var(--surface-2)]/60 hover:text-[color:var(--foreground)]"
                }`}
              >
                <span className="flex items-center gap-2">
                  <span
                    className={`h-1 w-1 rounded-full ${
                      active
                        ? "bg-[color:var(--foreground)]"
                        : "bg-transparent group-hover:bg-[color:var(--muted)]"
                    }`}
                  />
                  {link.label}
                </span>
                {link.shortcut ? (
                  <span className="mono text-[9px] text-[color:var(--muted)] opacity-0 group-hover:opacity-100">
                    {link.shortcut}
                  </span>
                ) : null}
              </Link>
            );
          })}
        </div>
      ))}

      <div className="mt-auto border-t border-[color:var(--border)] px-3 py-2.5">
        <div className="flex items-center gap-2">
          <span className="h-1.5 w-1.5 rounded-full bg-[color:var(--positive)]" />
          <span className="text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
            API healthy
          </span>
        </div>
        <div className="mt-1.5 mono text-[9px] leading-tight text-[color:var(--muted)]">
          ACCT DEMO-ACCT
          <br />
          NSE · BSE · MCX · INR
        </div>
      </div>
    </aside>
  );
}
