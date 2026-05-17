import { ReactNode } from "react";

type Tone = "neutral" | "positive" | "warning" | "danger" | "info";

export function Badge({
  children,
  tone = "neutral",
  uppercase = true,
  dot = false,
}: {
  children: ReactNode;
  tone?: Tone;
  uppercase?: boolean;
  dot?: boolean;
}) {
  const toneClass = {
    neutral:
      "bg-[color:var(--surface-2)] text-[color:var(--muted-strong)] border-[color:var(--border-strong)]",
    positive:
      "bg-[color:var(--positive-bg)] text-[color:var(--positive)] border-[color:var(--positive)]/30",
    warning:
      "bg-[color:var(--warning-bg)] text-[color:var(--warning)] border-[color:var(--warning)]/30",
    danger:
      "bg-[color:var(--danger-bg)] text-[color:var(--danger)] border-[color:var(--danger)]/30",
    info:
      "bg-[color:var(--info-bg)] text-[color:var(--info)] border-[color:var(--info)]/30",
  }[tone];

  const dotColor = {
    neutral: "bg-[color:var(--muted)]",
    positive: "bg-[color:var(--positive)]",
    warning: "bg-[color:var(--warning)]",
    danger: "bg-[color:var(--danger)]",
    info: "bg-[color:var(--info)]",
  }[tone];

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-[10px] font-medium leading-none ${
        uppercase ? "uppercase tracking-wider" : ""
      } ${toneClass}`}
    >
      {dot ? <span className={`h-1.5 w-1.5 rounded-full ${dotColor}`} /> : null}
      {children}
    </span>
  );
}

export function FlagChip({ flag }: { flag: string }) {
  const tone: Tone =
    flag === "PRICE_MISMATCH"
      ? "danger"
      : flag === "ORPHAN_TX"
      ? "warning"
      : flag === "STALE_VALUATION"
      ? "info"
      : "neutral";
  return (
    <Badge tone={tone} dot>
      {flag.replaceAll("_", " ")}
    </Badge>
  );
}

export function SeverityChip({ severity }: { severity: string }) {
  const tone: Tone =
    severity === "CRITICAL" || severity === "HIGH"
      ? "danger"
      : severity === "MEDIUM"
      ? "warning"
      : "neutral";
  return <Badge tone={tone}>{severity}</Badge>;
}

export function StateChip({ state }: { state: string }) {
  const tone: Tone =
    state === "RECONCILED"
      ? "positive"
      : state === "RESOLVED_OVERRIDE"
      ? "info"
      : state === "UNRECONCILED"
      ? "warning"
      : "neutral";
  return (
    <Badge tone={tone} dot>
      {state.replaceAll("_", " ")}
    </Badge>
  );
}
