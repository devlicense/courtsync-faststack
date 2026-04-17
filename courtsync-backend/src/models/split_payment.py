from datetime import datetime
from typing import Literal

from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel


class SplitPaymentParticipant(BaseModel):
    user: PydanticObjectId | None = None
    email: str | None = None
    status: Literal["pending", "paid", "declined", "expired"] = "pending"
    paidAt: datetime | None = None
    paymentId: PydanticObjectId | None = None


class SplitPayment(Document):
    booking: PydanticObjectId
    initiator: PydanticObjectId
    totalAmount: float
    splitCount: int = Field(..., ge=2, le=4)
    perPersonAmount: float
    participants: list[SplitPaymentParticipant] = Field(default_factory=list)
    status: Literal["pending", "partially_paid", "completed", "expired", "cancelled"] = "pending"
    expiresAt: datetime
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "split_payments"
        indexes = [
            IndexModel([("booking", ASCENDING)], name="split_booking"),
            IndexModel([("initiator", ASCENDING)], name="split_initiator"),
        ]
