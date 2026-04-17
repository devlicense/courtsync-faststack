from datetime import datetime
from typing import Any, Literal

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


MockEmailType = Literal[
    "welcome",
    "booking_confirmation",
    "booking_cancellation",
    "password_reset",
    "payment_receipt",
    "split_payment_invite",
    "reminder",
]


class MockEmail(Document):
    """Mock email record — the sendEmail util writes here instead of SMTP."""

    to: str
    from_: str = Field(default="noreply@courtsync.com", alias="from")
    subject: str
    body: str
    type: MockEmailType
    metadata: dict[str, Any] = Field(default_factory=dict)
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "mock_emails"
        indexes = [
            IndexModel([("to", ASCENDING), ("createdAt", DESCENDING)], name="mock_email_to_recent"),
        ]

    model_config = {"populate_by_name": True}
