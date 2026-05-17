CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$
BEGIN
  CREATE TYPE transaction_state AS ENUM (
    'INGESTED',
    'RECONCILED',
    'UNRECONCILED',
    'RESOLVED_OVERRIDE'
  );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$
BEGIN
  CREATE TYPE break_flag AS ENUM (
    'PRICE_MISMATCH',
    'ORPHAN_TX',
    'STALE_VALUATION'
  );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$
BEGIN
  CREATE TYPE match_pass AS ENUM (
    'PASS_1_EXACT',
    'PASS_2_TIME_PRICE_FUZZY'
  );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$
BEGIN
  CREATE TYPE instrument_type AS ENUM (
    'EQ_CASH',
    'FUT',
    'OPT_CE',
    'OPT_PE'
  );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS ingestion_batches (
  batch_id UUID PRIMARY KEY,
  source_name TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK (source_type IN ('BROKER_EXECUTION_CSV', 'INTERNAL_LEDGER_JSON', 'MARKET_PRICES_CSV', 'ZERODHA_TRADEBOOK_CSV', 'SYNTHESIZED_LEDGER_JSON')),
  file_name TEXT,
  file_checksum TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  row_count INTEGER NOT NULL CHECK (row_count >= 0),
  status TEXT NOT NULL CHECK (status IN ('RECEIVED', 'FAILED')),
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS broker_executions (
  broker_execution_id UUID PRIMARY KEY,
  batch_id UUID NOT NULL REFERENCES ingestion_batches(batch_id),
  external_tx_id TEXT NOT NULL,
  exchange_order_id TEXT,
  trade_date DATE NOT NULL,
  execution_ts TIMESTAMPTZ NOT NULL,
  settlement_date DATE,
  isin TEXT CHECK (isin IS NULL OR isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
  symbol TEXT NOT NULL,
  instrument_type instrument_type NOT NULL DEFAULT 'EQ_CASH',
  underlying TEXT,
  expiry DATE,
  strike NUMERIC(20, 8),
  lot_size INTEGER NOT NULL DEFAULT 1 CHECK (lot_size > 0),
  side TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
  quantity NUMERIC(20, 6) NOT NULL CHECK (quantity > 0),
  price NUMERIC(20, 8) NOT NULL CHECK (price > 0),
  gross_amount NUMERIC(20, 4) NOT NULL,
  currency CHAR(3) NOT NULL,
  counterparty_code TEXT NOT NULL,
  account_id TEXT,
  clearing_member_id TEXT,
  segment TEXT,
  settlement_type TEXT,
  fees NUMERIC(20, 4),
  taxes NUMERIC(20, 4),
  state transaction_state NOT NULL DEFAULT 'INGESTED',
  raw_payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (batch_id, external_tx_id),
  CHECK (instrument_type <> 'EQ_CASH' OR isin IS NOT NULL),
  CHECK (instrument_type = 'EQ_CASH' OR expiry IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS internal_ledger_entries (
  ledger_entry_id UUID PRIMARY KEY,
  batch_id UUID REFERENCES ingestion_batches(batch_id),
  internal_tx_id TEXT NOT NULL UNIQUE,
  trade_date DATE NOT NULL,
  booked_ts TIMESTAMPTZ NOT NULL,
  isin TEXT CHECK (isin IS NULL OR isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
  symbol TEXT NOT NULL,
  instrument_type instrument_type NOT NULL DEFAULT 'EQ_CASH',
  underlying TEXT,
  expiry DATE,
  strike NUMERIC(20, 8),
  lot_size INTEGER NOT NULL DEFAULT 1 CHECK (lot_size > 0),
  side TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
  quantity NUMERIC(20, 6) NOT NULL CHECK (quantity > 0),
  booked_price NUMERIC(20, 8) NOT NULL CHECK (booked_price > 0),
  booked_amount NUMERIC(20, 4) NOT NULL,
  currency CHAR(3) NOT NULL,
  counterparty_code TEXT NOT NULL,
  account_id TEXT,
  book TEXT,
  valuation_ts TIMESTAMPTZ,
  state transaction_state NOT NULL DEFAULT 'INGESTED',
  raw_payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (instrument_type <> 'EQ_CASH' OR isin IS NOT NULL),
  CHECK (instrument_type = 'EQ_CASH' OR expiry IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS reconciliation_runs (
  run_id UUID PRIMARY KEY,
  broker_batch_id UUID NOT NULL REFERENCES ingestion_batches(batch_id),
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at TIMESTAMPTZ,
  status TEXT NOT NULL CHECK (status IN ('RUNNING', 'COMPLETED', 'FAILED')),
  exact_match_count INTEGER NOT NULL DEFAULT 0,
  fuzzy_match_count INTEGER NOT NULL DEFAULT 0,
  break_count INTEGER NOT NULL DEFAULT 0,
  run_metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS reconciliation_matches (
  match_id UUID PRIMARY KEY,
  run_id UUID NOT NULL REFERENCES reconciliation_runs(run_id),
  broker_execution_id UUID NOT NULL REFERENCES broker_executions(broker_execution_id),
  ledger_entry_id UUID NOT NULL REFERENCES internal_ledger_entries(ledger_entry_id),
  match_pass match_pass NOT NULL,
  time_delta_ms INTEGER,
  price_delta_bps NUMERIC(12, 6),
  amount_delta NUMERIC(20, 4),
  matched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (broker_execution_id),
  UNIQUE (ledger_entry_id)
);

CREATE TABLE IF NOT EXISTS reconciliation_breaks (
  break_id UUID PRIMARY KEY,
  run_id UUID NOT NULL REFERENCES reconciliation_runs(run_id),
  broker_execution_id UUID REFERENCES broker_executions(broker_execution_id),
  ledger_entry_id UUID REFERENCES internal_ledger_entries(ledger_entry_id),
  flag break_flag NOT NULL,
  state transaction_state NOT NULL DEFAULT 'UNRECONCILED',
  severity TEXT NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
  details JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at TIMESTAMPTZ,
  CHECK (broker_execution_id IS NOT NULL OR ledger_entry_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS dead_letter_queue (
  dlq_id UUID PRIMARY KEY,
  break_id UUID NOT NULL REFERENCES reconciliation_breaks(break_id),
  reason break_flag NOT NULL,
  payload JSONB NOT NULL,
  retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
  routed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_retry_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS audit_log (
  audit_id UUID PRIMARY KEY,
  entity_type TEXT NOT NULL,
  entity_id UUID NOT NULL,
  previous_state TEXT,
  new_state TEXT NOT NULL,
  actor TEXT NOT NULL,
  justification TEXT NOT NULL CHECK (length(trim(justification)) >= 12),
  event_payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'audit_log is immutable';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS audit_log_no_update ON audit_log;
CREATE TRIGGER audit_log_no_update
BEFORE UPDATE OR DELETE ON audit_log
FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();

CREATE TABLE IF NOT EXISTS market_prices (
  market_price_id UUID PRIMARY KEY,
  batch_id UUID REFERENCES ingestion_batches(batch_id),
  price_ts TIMESTAMPTZ NOT NULL,
  trade_date DATE NOT NULL,
  isin TEXT CHECK (isin IS NULL OR isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
  symbol TEXT NOT NULL,
  close_price NUMERIC(20, 8) NOT NULL CHECK (close_price > 0),
  currency CHAR(3) NOT NULL,
  source_name TEXT NOT NULL,
  raw_payload JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (source_name, trade_date, symbol)
);

CREATE TABLE IF NOT EXISTS portfolio_exposures (
  exposure_id UUID PRIMARY KEY,
  as_of_ts TIMESTAMPTZ NOT NULL,
  symbol TEXT NOT NULL,
  isin TEXT NOT NULL,
  counterparty_code TEXT NOT NULL,
  net_quantity NUMERIC(20, 6) NOT NULL,
  market_price NUMERIC(20, 8) NOT NULL,
  exposure_amount NUMERIC(20, 4) NOT NULL,
  capital_base NUMERIC(20, 4) NOT NULL CHECK (capital_base > 0),
  exposure_pct NUMERIC(12, 8) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS risk_results (
  risk_result_id UUID PRIMARY KEY,
  as_of_ts TIMESTAMPTZ NOT NULL,
  window_days INTEGER NOT NULL CHECK (window_days >= 2),
  confidence_level NUMERIC(6, 4) NOT NULL CHECK (confidence_level > 0 AND confidence_level < 1),
  historical_var NUMERIC(20, 4) NOT NULL,
  portfolio_value NUMERIC(20, 4) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  result_payload JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS concentration_alerts (
  alert_id UUID PRIMARY KEY,
  risk_result_id UUID REFERENCES risk_results(risk_result_id),
  as_of_ts TIMESTAMPTZ NOT NULL,
  dimension TEXT NOT NULL CHECK (dimension IN ('SYMBOL', 'COUNTERPARTY')),
  dimension_value TEXT NOT NULL,
  exposure_pct NUMERIC(12, 8) NOT NULL,
  limit_pct NUMERIC(12, 8) NOT NULL DEFAULT 0.15,
  status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'ACKNOWLEDGED', 'CLOSED')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_broker_batch_state ON broker_executions(batch_id, state);
CREATE INDEX IF NOT EXISTS idx_broker_exact ON broker_executions(external_tx_id, isin, gross_amount);
CREATE INDEX IF NOT EXISTS idx_broker_fuzzy ON broker_executions(trade_date, isin, symbol, side, counterparty_code, execution_ts);

CREATE INDEX IF NOT EXISTS idx_ledger_state ON internal_ledger_entries(state);
CREATE INDEX IF NOT EXISTS idx_ledger_exact ON internal_ledger_entries(internal_tx_id, isin, booked_amount);
CREATE INDEX IF NOT EXISTS idx_ledger_fuzzy ON internal_ledger_entries(trade_date, isin, symbol, side, counterparty_code, booked_ts);

CREATE INDEX IF NOT EXISTS idx_breaks_state ON reconciliation_breaks(state);
CREATE INDEX IF NOT EXISTS idx_dlq_reason ON dead_letter_queue(reason, routed_at);
CREATE INDEX IF NOT EXISTS idx_market_prices_history ON market_prices(symbol, isin, trade_date);
