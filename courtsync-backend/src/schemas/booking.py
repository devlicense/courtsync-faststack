from pydantic import BaseModel


class BookingCreateIn(BaseModel):
    slotId: str
    venueId: str | None = None
    courtId: str | None = None
    notes: str | None = None


class BookingCancelIn(BaseModel):
    reason: str | None = None


class RecurringBookingIn(BaseModel):
    slotId: str
    weeks: int
    dayOfWeek: int | None = None
