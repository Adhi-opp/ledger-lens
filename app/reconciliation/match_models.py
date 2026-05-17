from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from app.domain.enums import BreakFlag, MatchPass


@dataclass(frozen=True)
class MatchCandidate:
    broker_execution_id: UUID
    ledger_entry_id: UUID
    match_pass: MatchPass
    time_delta_ms: int | None
    price_delta_bps: Decimal | None
    amount_delta: Decimal | None


@dataclass(frozen=True)
class BreakCandidate:
    flag: BreakFlag
    severity: str
    broker_execution_id: UUID | None
    ledger_entry_id: UUID | None
    details: dict
