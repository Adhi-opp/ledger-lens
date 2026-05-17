from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class RiskRunRequest(BaseModel):
    capital_base: Decimal = Field(gt=0)
    as_of_ts: datetime | None = None
    window_days: int = Field(default=30, ge=2)
    confidence_level: float = Field(default=0.99, gt=0, lt=1)


class RiskRunResponse(BaseModel):
    risk_result_id: UUID
    exposure_count: int
    alert_count: int
    historical_var: Decimal
    portfolio_value: Decimal
