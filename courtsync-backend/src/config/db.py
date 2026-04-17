from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from .settings import settings

_client: AsyncIOMotorClient | None = None


async def init_db() -> None:
    """Connect to MongoDB and initialise Beanie with every Document model."""
    global _client

    # Import models lazily to avoid circular imports at module load time.
    from src.models import (
        User,
        Venue,
        Court,
        Slot,
        Booking,
        Payment,
        SplitPayment,
        Review,
        Notification,
        MockEmail,
        Holiday,
    )

    _client = AsyncIOMotorClient(settings.mongodb_uri)
    # Pull DB name from the URI path; fall back to "courtsync".
    db_name = _client.get_default_database().name if _client.get_default_database() is not None else "courtsync"
    database = _client[db_name]

    await init_beanie(
        database=database,
        document_models=[
            User,
            Venue,
            Court,
            Slot,
            Booking,
            Payment,
            SplitPayment,
            Review,
            Notification,
            MockEmail,
            Holiday,
        ],
    )
    print(f"MongoDB connected: {db_name}")


def get_db() -> AsyncIOMotorClient | None:
    return _client


async def close_db() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
