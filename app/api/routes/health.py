from fastapi import APIRouter

from app.db import ping_database

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health_check() -> dict[str, str]:
    ping_database()
    return {"status": "ok"}
