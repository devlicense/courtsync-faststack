from typing import Literal

from pydantic import BaseModel, Field


class PaymentOrderIn(BaseModel):
    bookingId: str
    method: Literal["card", "upi", "wallet", "net_banking"] | None = "card"


class PaymentVerifyIn(BaseModel):
    gateway_order_id: str
    gateway_payment_id: str
    gateway_signature: str


class PaymentRefundIn(BaseModel):
    amount: float | None = None


class PaymentWebhookIn(BaseModel):
    order_id: str
    payment_id: str
    status: str


class SplitParticipantIn(BaseModel):
    email: str
    userId: str | None = None


class SplitPaymentIn(BaseModel):
    bookingId: str
    participants: list[SplitParticipantIn] = Field(..., min_length=1, max_length=3)
