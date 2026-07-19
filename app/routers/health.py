from fastapi import APIRouter

from app.db import get_database
from app.models import HealthResponse


router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def healthcheck() -> HealthResponse:
    database = get_database()
    await database.command("ping")
    return HealthResponse()