from __future__ import annotations

import json
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text


def insert_audit_log(
    conn: Any,
    entity_type: str,
    entity_id: UUID,
    previous_state: str | None,
    new_state: str,
    actor: str,
    justification: str,
    event_payload: dict[str, Any],
) -> None:
    conn.execute(
        text(
            """
            INSERT INTO audit_log (
              audit_id, entity_type, entity_id, previous_state, new_state, actor,
              justification, event_payload
            )
            VALUES (
              :audit_id, :entity_type, :entity_id, :previous_state, :new_state,
              :actor, :justification, CAST(:event_payload AS jsonb)
            )
            """
        ),
        {
            "audit_id": uuid4(),
            "entity_type": entity_type,
            "entity_id": entity_id,
            "previous_state": previous_state,
            "new_state": new_state,
            "actor": actor,
            "justification": justification,
            "event_payload": json.dumps(event_payload, default=str, separators=(",", ":")),
        },
    )
