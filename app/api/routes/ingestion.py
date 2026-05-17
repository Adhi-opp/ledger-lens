from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from app.ingestion.service import (
    ingest_broker_csv,
    ingest_market_prices_csv,
    ingest_subledger_json,
    ingest_zerodha_tradebook,
)
from app.schemas.ingestion import IngestionResponse

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


@router.post("/zerodha-tradebook", response_model=IngestionResponse)
async def upload_zerodha_tradebook(
    file: UploadFile = File(...),
    source_name: str = Query(default="ZERODHA_TRADEBOOK"),
    counterparty_code: str = Query(default="ZERODHA"),
    account_id: str | None = Query(default=None),
) -> IngestionResponse:
    """Ingest a Zerodha tradebook CSV (EQ, FO, or COM) into broker_executions."""
    content = await file.read()
    try:
        result = ingest_zerodha_tradebook(
            content,
            file.filename or "tradebook.csv",
            source_name,
            counterparty_code=counterparty_code,
            account_id=account_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return IngestionResponse(**result.__dict__)


@router.post("/broker-executions", response_model=IngestionResponse)
async def upload_broker_executions(
    file: UploadFile = File(...),
    source_name: str = Query(default="NSE_CM_BROKER_EXECUTION_REPORT"),
) -> IngestionResponse:
    content = await file.read()
    try:
        result = ingest_broker_csv(content, file.filename or "broker_executions.csv", source_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return IngestionResponse(**result.__dict__)


@router.post("/internal-ledger", response_model=IngestionResponse)
async def upload_internal_ledger(
    file: UploadFile = File(...),
    source_name: str = Query(default="INTERNAL_SUBLEDGER_SNAPSHOT"),
) -> IngestionResponse:
    content = await file.read()
    try:
        result = ingest_subledger_json(content, file.filename or "internal_ledger.json", source_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return IngestionResponse(**result.__dict__)


@router.post("/market-prices", response_model=IngestionResponse)
async def upload_market_prices(
    file: UploadFile = File(...),
    source_name: str = Query(default="NSE_EOD_BHAVCOPY"),
) -> IngestionResponse:
    content = await file.read()
    try:
        result = ingest_market_prices_csv(content, file.filename or "market_prices.csv", source_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return IngestionResponse(**result.__dict__)
