from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING

from app.config import get_settings


_client: AsyncIOMotorClient | None = None


def get_database() -> AsyncIOMotorDatabase:
    global _client

    if _client is None:
        settings = get_settings()
        _client = AsyncIOMotorClient(settings.mongodb_uri)

    return _client[get_settings().database_name]


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db["users"].create_index([("email", ASCENDING)], unique=True)