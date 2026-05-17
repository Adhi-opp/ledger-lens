from uuid import UUID

from pydantic import BaseModel, Field


class OverrideRequest(BaseModel):
    actor: str = Field(min_length=3)
    justification: str = Field(min_length=12)


class OverrideResponse(BaseModel):
    break_id: UUID
    state: str
    actor: str
