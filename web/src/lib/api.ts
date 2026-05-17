const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export type ReconciliationRun = {
  run_id: string;
  broker_batch_id: string;
  started_at: string;
  completed_at: string | null;
  status: "RUNNING" | "COMPLETED" | "FAILED";
  exact_match_count: number;
  fuzzy_match_count: number;
  break_count: number;
  source_name: string | null;
  file_name: string | null;
  stp_rate: string;
  break_breakdown: Record<string, number> | null;
};

export type BreakRow = {
  break_id: string;
  run_id: string;
  broker_execution_id: string | null;
  ledger_entry_id: string | null;
  flag: "PRICE_MISMATCH" | "ORPHAN_TX" | "STALE_VALUATION";
  state: "UNRECONCILED" | "RESOLVED_OVERRIDE";
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  details: Record<string, unknown>;
  created_at: string;
  resolved_at: string | null;
};

export type BrokerExecution = {
  broker_execution_id: string;
  external_tx_id: string;
  trade_date: string;
  execution_ts: string;
  isin: string | null;
  symbol: string;
  instrument_type: string;
  underlying: string | null;
  expiry: string | null;
  strike: string | null;
  lot_size: number;
  side: "BUY" | "SELL";
  quantity: string;
  price: string;
  gross_amount: string;
  currency: string;
  counterparty_code: string;
  segment: string | null;
  state: string;
};

export type LedgerEntry = {
  ledger_entry_id: string;
  internal_tx_id: string;
  trade_date: string;
  booked_ts: string;
  isin: string | null;
  symbol: string;
  instrument_type: string;
  underlying: string | null;
  expiry: string | null;
  strike: string | null;
  lot_size: number;
  side: "BUY" | "SELL";
  quantity: string;
  booked_price: string;
  booked_amount: string;
  currency: string;
  counterparty_code: string;
  book: string | null;
  valuation_ts: string | null;
  state: string;
};

export type AuditEvent = {
  audit_id: string;
  entity_type: string;
  entity_id?: string;
  previous_state: string | null;
  new_state: string;
  actor: string;
  justification: string;
  created_at: string;
  actor_kind?: "SYSTEM" | "HUMAN";
  resolved_run_id?: string | null;
  event_payload?: Record<string, unknown>;
};

export type BreakDetail = {
  break: BreakRow;
  broker: BrokerExecution | null;
  ledger: LedgerEntry | null;
  audit_trail: AuditEvent[];
};

async function get<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { cache: "no-store", ...init });
  if (!res.ok) {
    throw new Error(`${res.status} ${res.statusText} for ${path}`);
  }
  return res.json() as Promise<T>;
}

export async function listRuns(limit = 20): Promise<ReconciliationRun[]> {
  return get(`/reconciliation/runs?limit=${limit}`);
}

export async function listBreaks(params: {
  state?: string;
  flag?: string;
  limit?: number;
} = {}): Promise<BreakRow[]> {
  const qs = new URLSearchParams();
  if (params.state) qs.set("state", params.state);
  if (params.flag) qs.set("flag", params.flag);
  qs.set("limit", String(params.limit ?? 200));
  return get(`/breaks?${qs.toString()}`);
}

export async function getBreakDetail(id: string): Promise<BreakDetail> {
  return get(`/breaks/${id}`);
}

export async function listAuditEvents(params: {
  run_id?: string;
  entity_type?: string;
  actor_contains?: string;
  limit?: number;
} = {}): Promise<AuditEvent[]> {
  const qs = new URLSearchParams();
  if (params.run_id) qs.set("run_id", params.run_id);
  if (params.entity_type) qs.set("entity_type", params.entity_type);
  if (params.actor_contains) qs.set("actor_contains", params.actor_contains);
  qs.set("limit", String(params.limit ?? 500));
  return get(`/audit?${qs.toString()}`);
}

export async function resolveOverride(
  id: string,
  body: { actor: string; justification: string }
): Promise<BreakRow> {
  const res = await fetch(`${BASE}/breaks/${id}/resolve-override`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json();
}
