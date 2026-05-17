from uuid import UUID

from pydantic import BaseModel


class ReconciliationRunRequest(BaseModel):
    broker_batch_id: UUID


class ReconciliationRunResponse(BaseModel):
    run_id: UUID
    exact_match_count: int
    fuzzy_match_count: int
    break_count: int
