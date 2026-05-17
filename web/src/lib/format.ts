export function fmtPct(value: string | number, fractionDigits = 1): string {
  const n = typeof value === "string" ? parseFloat(value) : value;
  if (!isFinite(n)) return "—";
  return `${(n * 100).toFixed(fractionDigits)}%`;
}

export function fmtNum(value: string | number | null | undefined, fractionDigits = 2): string {
  if (value === null || value === undefined || value === "") return "—";
  const n = typeof value === "string" ? parseFloat(value) : value;
  if (!isFinite(n)) return "—";
  return n.toLocaleString("en-IN", {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  });
}

export function fmtInt(value: number | string | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const n = typeof value === "string" ? parseFloat(value) : value;
  if (!isFinite(n)) return "—";
  return Math.round(n).toLocaleString("en-IN");
}

export function fmtTs(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    return d.toISOString().replace("T", " ").slice(0, 19) + "Z";
  } catch {
    return iso;
  }
}

export function fmtShortId(id: string | null | undefined, n = 8): string {
  if (!id) return "—";
  return id.length > n ? id.slice(0, n) : id;
}

export function fmtBps(broker: string, ledger: string): string {
  const b = parseFloat(broker);
  const l = parseFloat(ledger);
  if (!b || !isFinite(b) || !isFinite(l)) return "—";
  const bps = ((l - b) / b) * 10_000;
  const sign = bps >= 0 ? "+" : "";
  return `${sign}${bps.toFixed(2)} bps`;
}
