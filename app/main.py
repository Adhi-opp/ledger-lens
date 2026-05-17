from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, audit, breaks, health, ingestion, reconciliation, risk

app = FastAPI(
    title="LedgerLens",
    description="Enterprise FinOps reconciliation, ledger control, and risk workflow engine.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(ingestion.router)
app.include_router(reconciliation.router)
app.include_router(breaks.router)
app.include_router(risk.router)
app.include_router(audit.router)
app.include_router(admin.router)
