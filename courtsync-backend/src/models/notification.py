from datetime import datetime
from typing import Any, Literal

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


NotificationType = Literal[
    "booking_confirmed",
    "booking_cancelled",
    "payment_success",
    "payment_failed",
    "review_response",
    "slot_available",
    "split_payment_request",
    "split_payment_update",
    "reminder",
    "system",
]


class Notification(Document):
    user: PydanticObjectId
    type: NotificationType
    title: str
    message: str
    isRead: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "notifications"
        indexes = [
            IndexModel(
                [("user", ASCENDING), ("isRead", ASCENDING), ("createdAt", DESCENDING)],
                name="notif_user_read_recent",
            ),
        ]
