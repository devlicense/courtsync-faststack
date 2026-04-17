from datetime import datetime
from typing import Any, Literal

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class Payment(Document):
    booking: PydanticObjectId
    user: PydanticObjectId
    amount: float
    currency: str = "INR"
    status: Literal["pending", "completed", "failed", "refunded"] = "pending"
    method: Literal["card", "upi", "wallet", "net_banking"] = "card"
    gatewayOrderId: str = ""
    gatewayPaymentId: str = ""
    gatewaySignature: str = ""
    refundId: str = ""
    refundAmount: float = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "payments"
        indexes = [
            IndexModel([("booking", ASCENDING)], name="payment_booking"),
            IndexModel([("user", ASCENDING)], name="payment_user"),
            IndexModel([("gatewayOrderId", ASCENDING)], name="payment_order"),
        ]
