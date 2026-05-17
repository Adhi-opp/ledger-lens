from fastapi import APIRouter, HTTPException

from app.risk.service import run_risk
from app.schemas.risk import RiskRunRequest, RiskRunResponse

router = APIRouter(prefix="/risk", tags=["risk"])


@router.post("/runs", response_model=RiskRunResponse)
def create_risk_run(request: RiskRunRequest) -> RiskRunResponse:
    try:
        result = run_risk(
            capital_base=request.capital_base,
            as_of_ts=request.as_of_ts,
            window_days=request.window_days,
            confidence_level=request.confidence_level,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RiskRunResponse(**result.__dict__)
