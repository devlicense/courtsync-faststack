from datetime import datetime
from typing import Literal

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class Court(Document):
    venue: PydanticObjectId
    name: str = Field(..., max_length=100)
    type: Literal["singles", "doubles", "multi"] = "doubles"
    surface: Literal["wooden", "synthetic", "cement", "mat"] = "synthetic"
    isActive: bool = True
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "courts"
        indexes = [
            IndexModel(
                [("venue", ASCENDING), ("name", ASCENDING)],
                unique=True,
                name="court_venue_name_unique",
            ),
        ]
