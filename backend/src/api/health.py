from fastapi import APIRouter

from ..config import get_settings
from ..database import check_db_connection

router = APIRouter()


@router.get("/health")
async def health_check() -> dict:
    db_connected = check_db_connection()
    return {
        "status": "healthy" if db_connected else "degraded",
        "version": get_settings().APP_VERSION,
        "services": {"database": "connected" if db_connected else "disconnected"},
    }
