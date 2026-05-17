from uuid import UUID

from pydantic import BaseModel


class IngestionResponse(BaseModel):
    batch_id: UUID
    row_count: int
    source_type: str
    file_checksum: str
