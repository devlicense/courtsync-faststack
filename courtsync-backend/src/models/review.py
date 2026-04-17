from datetime import datetime

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class Review(Document):
    user: PydanticObjectId
    venue: PydanticObjectId
    booking: PydanticObjectId | None = None
    rating: int = Field(..., ge=1, le=5)
    comment: str = ""
    isVisible: bool = True
    isFlagged: bool = False
    flaggedBy: PydanticObjectId | None = None
    flagReason: str = ""
    moderatedBy: PydanticObjectId | None = None
    moderationNote: str = ""
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "reviews"
        indexes = [
            IndexModel([("venue", ASCENDING), ("createdAt", DESCENDING)], name="review_venue_recent"),
            IndexModel([("user", ASCENDING), ("venue", ASCENDING)], name="review_user_venue"),
        ]
