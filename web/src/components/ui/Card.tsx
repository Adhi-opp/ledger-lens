import { ReactNode } from "react";

export function Card({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`border border-[color:var(--border)] bg-[color:var(--surface)] ${className}`}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  subtitle,
  right,
  dense = false,
}: {
  title: string;
  subtitle?: ReactNode;
  right?: ReactNode;
  dense?: boolean;
}) {
  return (
    <div
      className={`flex items-start justify-between gap-4 border-b border-[color:var(--border)] ${
        dense ? "px-3 py-2" : "px-4 py-3"
      }`}
    >
      <div>
        <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[color:var(--muted-strong)]">
          {title}
        </h3>
        {subtitle ? (
          <div className="mt-1 text-xs text-[color:var(--muted)]">{subtitle}</div>
        ) : null}
      </div>
      {right}
    </div>
  );
}

export function CardBody({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`p-4 ${className}`}>{children}</div>;
}

export function StatTile({
  label,
  value,
  hint,
  tone = "default",
  trailing,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: "default" | "positive" | "warning" | "danger";
  trailing?: ReactNode;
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
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10px] uppercase tracking-wider text-[color:var(--muted)]">
          {label}
        </span>
        {trailing}
      </div>
      <div className={`text-xl font-semibold num leading-tight ${toneClass}`}>
        {value}
      </div>
      {hint ? (
        <div className="text-[10px] text-[color:var(--muted)]">{hint}</div>
      ) : null}
    </div>
  );
}
