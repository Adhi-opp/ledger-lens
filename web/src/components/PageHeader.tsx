import { ReactNode } from "react";

export function PageHeader({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle?: ReactNode;
  right?: ReactNode;
}) {
  return (
    <div className="border-b border-[color:var(--border)] bg-[color:var(--surface)] px-6 py-4">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
          {subtitle ? (
            <p className="mt-1 text-sm text-[color:var(--muted)]">{subtitle}</p>
          ) : null}
        </div>
        {right}
      </div>
    </div>
  );
}
