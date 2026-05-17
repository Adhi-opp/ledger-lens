# LedgerLens one-command demo loader (PowerShell).
#
# Synthesizes the internal sub-ledger from your real broker tradebook, uploads
# both sides to the API, and triggers a reconciliation run.
#
# Usage:
#   .\scripts\demo_load.ps1                              # default FO file
#   .\scripts\demo_load.ps1 -Input data\tradebook-EQ.csv # custom input
#
# Parameters:
#   -Input        Path to the broker tradebook CSV (default data\tradebook-FO.csv)
#   -ApiBase      API base URL (default http://localhost:8000)
#   -AccountId    Account id label (default DEMO-ACCT)
#   -Seed         Synth seed (default 42)

param(
    [string]$Input     = "data\tradebook-FO.csv",
    [string]$ApiBase   = "http://localhost:8000",
    [string]$AccountId = "DEMO-ACCT",
    [int]   $Seed      = 42
)

$ErrorActionPreference = "Stop"

function Say($msg) { Write-Host "▸ $msg" -ForegroundColor White }
function Ok($msg)  { Write-Host "✓ $msg" -ForegroundColor Green }
function Die($msg) { Write-Host "✗ $msg" -ForegroundColor Red; exit 1 }

if (-not (Test-Path $Input)) {
    Die "Input file not found: $Input. Drop a Zerodha tradebook CSV at that path and rerun."
}

$BaseName     = [IO.Path]::GetFileNameWithoutExtension($Input)
$Suffix       = $BaseName.Split('-')[-1]
$SourceLabel  = "ZERODHA_$Suffix"
$LedgerOut    = "data\synthesized-ledger-$Suffix.json"
$GroundOut    = "data\ground-truth-$Suffix.json"

# ---- step 0: API health ----------------------------------------------------
Say "Checking API at $ApiBase"
try {
    Invoke-RestMethod -Uri "$ApiBase/health" -TimeoutSec 5 | Out-Null
} catch {
    Die "API not reachable. Start it with: docker compose up -d --build"
}
Ok "API healthy"

# ---- step 0.5: reset previous demo state -----------------------------------
Say "Resetting previous reconciliation state"
Invoke-RestMethod -Uri "$ApiBase/admin/reset" -Method Post | Out-Null
Ok "State cleared"

# ---- step 1: synthesize ----------------------------------------------------
Say "Synthesizing internal sub-ledger from $Input (seed=$Seed)"
& python scripts\synthesize_subledger.py `
    --input $Input `
    --out $LedgerOut `
    --ground-truth $GroundOut `
    --seed $Seed `
    --account-id $AccountId | Out-Null
if ($LASTEXITCODE -ne 0) { Die "synthesizer failed (exit $LASTEXITCODE)" }
Ok "Wrote $LedgerOut and $GroundOut"

# ---- step 2: ingest broker -------------------------------------------------
Say "Ingesting broker side: $Input"
$BrokerUri = "$ApiBase/ingestion/zerodha-tradebook?source_name=$SourceLabel&counterparty_code=ZERODHA&account_id=$AccountId"
$BrokerResp = Invoke-RestMethod -Uri $BrokerUri -Method Post -Form @{ file = Get-Item $Input }
if (-not $BrokerResp.batch_id) { Die "broker upload returned no batch_id" }
Ok "Broker batch $($BrokerResp.batch_id) ($($BrokerResp.row_count) rows)"

# ---- step 3: ingest ledger -------------------------------------------------
Say "Ingesting ledger side: $LedgerOut"
$LedgerUri  = "$ApiBase/ingestion/internal-ledger?source_name=SYNTH_$SourceLabel"
$LedgerResp = Invoke-RestMethod -Uri $LedgerUri -Method Post -Form @{ file = Get-Item $LedgerOut }
if (-not $LedgerResp.batch_id) { Die "ledger upload returned no batch_id" }
Ok "Ledger batch $($LedgerResp.batch_id) ($($LedgerResp.row_count) rows)"

# ---- step 4: run reconciliation -------------------------------------------
Say "Running reconciliation"
$ReconBody = @{ broker_batch_id = $BrokerResp.batch_id } | ConvertTo-Json
$ReconResp = Invoke-RestMethod -Uri "$ApiBase/reconciliation/runs" -Method Post `
    -ContentType "application/json" -Body $ReconBody
if (-not $ReconResp.run_id) { Die "reconciliation returned no run_id" }

$Total = $ReconResp.exact_match_count + $ReconResp.fuzzy_match_count + $ReconResp.break_count
$Stp = if ($Total -gt 0) {
    "{0:N2}" -f ((($ReconResp.exact_match_count + $ReconResp.fuzzy_match_count) / $Total) * 100)
} else { "0.00" }

# ---- summary ---------------------------------------------------------------
Write-Host ""
Write-Host "Reconciliation complete" -ForegroundColor White
Write-Host "  run_id       $($ReconResp.run_id)"
Write-Host "  source       $Input"
Write-Host "  exact (P1)   $($ReconResp.exact_match_count)"
Write-Host "  fuzzy (P2)   $($ReconResp.fuzzy_match_count)"
Write-Host "  breaks       $($ReconResp.break_count)"
Write-Host "  STP rate     $Stp%"
Write-Host ""
Write-Host "Open the workbench →  http://localhost:3000/breaks" -ForegroundColor Cyan
