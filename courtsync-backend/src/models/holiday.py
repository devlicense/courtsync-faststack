from datetime import datetime

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class Holiday(Document):
    name: str
    date: str  # 'YYYY-MM-DD'
    multiplier: float = 2.5
    isActive: bool = True
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "holidays"
        indexes = [
            IndexModel([("date", ASCENDING)], unique=True, name="holiday_date_unique"),
        ]
