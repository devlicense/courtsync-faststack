from datetime import datetime
from typing import Literal

from beanie import Document, PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class Booking(Document):
    """A booked slot.

    BUG: BE-10 — there is no compound unique index on (slot, status) to
    prevent two confirmed bookings for the same slot. Without it, a race in
    the booking route can double-book a court.
    """

    user: PydanticObjectId
    venue: PydanticObjectId
    court: PydanticObjectId
    slot: PydanticObjectId
    status: Literal["pending", "locked", "confirmed", "completed", "cancelled"] = "pending"
    totalAmount: float
    paymentStatus: Literal["pending", "paid", "refunded", "partially_refunded", "failed"] = "pending"
    bookingDate: str  # 'YYYY-MM-DD'
    startTime: str  # 'HH:mm'
    endTime: str  # 'HH:mm'
    isRecurring: bool = False
    recurringWeeks: int = 0
    recurringDay: int | None = None
    parentBooking: PydanticObjectId | None = None
    cancellationReason: str = ""
    refundAmount: float = 0
    refundPercentage: float = 0
    players: list[PydanticObjectId] = Field(default_factory=list)
    notes: str = ""
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "bookings"
        indexes = [
            IndexModel([("user", ASCENDING), ("status", ASCENDING)], name="booking_user_status"),
            IndexModel([("venue", ASCENDING), ("bookingDate", ASCENDING)], name="booking_venue_date"),
            # BUG: BE-10 — no compound unique index on (slot, status) to
            # prevent duplicate confirmed bookings on the same slot.
        ]
