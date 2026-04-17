from datetime import datetime
from typing import Literal

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class Slot(Document):
    court: PydanticObjectId
    venue: PydanticObjectId
    date: str  # 'YYYY-MM-DD'
    startTime: str  # 'HH:mm'
    endTime: str  # 'HH:mm'
    price: float
    basePrice: float
    status: Literal["available", "locked", "booked", "maintenance"] = "available"
    lockedBy: PydanticObjectId | None = None
    lockedAt: datetime | None = None
    lockExpiresAt: datetime | None = None
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "slots"
        indexes = [
            IndexModel(
                [("court", ASCENDING), ("date", ASCENDING), ("startTime", ASCENDING)],
                name="slot_court_date_time",
            ),
            IndexModel([("venue", ASCENDING), ("date", ASCENDING)], name="slot_venue_date"),
            IndexModel([("status", ASCENDING)], name="slot_status"),
        ]
