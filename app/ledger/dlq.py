from __future__ import annotations

from typing import Any

from sqlalchemy import text

from app.db import transaction
from app.domain.enums import BreakFlag


def list_dlq(reason: BreakFlag | None = None, limit: int = 100) -> list[dict[str, Any]]:
    with transaction() as conn:
        if reason:
            rows = conn.execute(
                text(
                    """
                    SELECT *
                    FROM dead_letter_queue
                    WHERE reason = :reason
                    ORDER BY routed_at DESC
                    LIMIT :limit
                    """
                ),
                {"reason": reason.value, "limit": limit},
            ).mappings()
        else:
            rows = conn.execute(
                text(
                    """
                    SELECT *
                    FROM dead_letter_queue
                    ORDER BY routed_at DESC
                    LIMIT :limit
                    """
                ),
                {"limit": limit},
            ).mappings()
        return [dict(row) for row in rows]
