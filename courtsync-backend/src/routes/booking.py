"""Booking routes.

Intentional bugs:
* BE-07 — POST `/api/bookings` performs no validation of the slot state. A
  user can book a slot that's already locked by someone else or already
  booked.
* BE-10 — no compound unique index on (slot, status) in the Booking
  Document (see models/booking.py) so race wins double-book.
* BE-12 — cancel hardcodes `refundPercentage=100`. The `calculate_refund`
  util exists in `utils/pricing.py` but is never imported here.
* BE-15 — `send_email` is awaited on the happy path; if it raises the whole
  booking response fails.
* BE-21 — no rate limiting on POST `/api/bookings`.
"""

from datetime import date, datetime, timedelta
from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import get_current_user
from src.models import Booking, Court, Notification, Slot, User, Venue
from src.schemas import (
    ApiResponse,
    BookingCancelIn,
    BookingCreateIn,
    RecurringBookingIn,
)
from src.utils import send_email


router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@router.post("", status_code=201, response_model=ApiResponse)
async def create_booking(
    payload: BookingCreateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-21 — no rate limiting here.
    slot = await Slot.get(PydanticObjectId(payload.slotId))
    if slot is None:
        raise HTTPException(404, "Slot not found")

    # BUG: BE-07 — we don't check slot.status at all. Should reject if not
    # locked-by-user or available.
    booking = Booking(
        user=user.id,
        venue=PydanticObjectId(payload.venueId) if payload.venueId else slot.venue,
        court=PydanticObjectId(payload.courtId) if payload.courtId else slot.court,
        slot=slot.id,
        status="pending",
        totalAmount=slot.price,
        bookingDate=slot.date,
        startTime=slot.startTime,
        endTime=slot.endTime,
        notes=payload.notes or "",
    )
    await booking.insert()

    # Flip slot to booked (also no atomicity — BE-10 compounds with BE-09).
    slot.status = "booked"
    await slot.save()

    # BUG: BE-15 — awaited on the request path. A sendEmail failure would
    # crash the booking response. Fix: schedule as BackgroundTask.
    await send_email(
        to=user.email,
        subject="Booking Confirmation - CourtSync",
        body=f"Your booking for {slot.date} at {slot.startTime} has been created.",
        type="booking_confirmation",
        metadata={"bookingId": str(booking.id)},
    )

    await Notification(
        user=user.id,
        type="booking_confirmed",
        title="Booking Created",
        message=f"Your booking for {slot.date} at {slot.startTime} has been created.",
        metadata={"bookingId": str(booking.id)},
    ).insert()

    return ApiResponse(success=True, data={"booking": _booking_dict(booking)})


@router.get("", response_model=ApiResponse)
async def list_my_bookings(
    user: Annotated[User, Depends(get_current_user)],
    status: str | None = None,
    page: int = 1,
    limit: int = 10,
) -> ApiResponse:
    filter_dict: dict = {"user": user.id}
    if status:
        filter_dict["status"] = status

    bookings = (
        await Booking.find(filter_dict)
        .sort([("createdAt", -1)])
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list()
    )
    total = await Booking.find(filter_dict).count()

    # Hydrate venue/court/slot — Beanie does not auto-populate like Mongoose.
    hydrated: list[dict] = []
    for b in bookings:
        venue = await Venue.get(b.venue)
        court = await Court.get(b.court)
        slot = await Slot.get(b.slot)
        d = _booking_dict(b)
        d["venue"] = _shallow_venue(venue) if venue else None
        d["court"] = _shallow_court(court) if court else None
        d["slot"] = _shallow_slot(slot) if slot else None
        hydrated.append(d)

    return ApiResponse(
        success=True,
        data={
            "bookings": hydrated,
            "pagination": {"page": page, "limit": limit, "total": total},
        },
    )


@router.get("/{booking_id}", response_model=ApiResponse)
async def get_booking(
    booking_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    booking = await Booking.get(PydanticObjectId(booking_id))
    if booking is None:
        raise HTTPException(404, "Booking not found")

    if str(booking.user) != str(user.id) and user.role != "admin":
        raise HTTPException(403, "Not authorized")

    venue = await Venue.get(booking.venue)
    court = await Court.get(booking.court)
    slot = await Slot.get(booking.slot)

    d = _booking_dict(booking)
    d["venue"] = _shallow_venue(venue) if venue else None
    d["court"] = _shallow_court(court) if court else None
    d["slot"] = _shallow_slot(slot) if slot else None
    return ApiResponse(success=True, data={"booking": d})


@router.post("/{booking_id}/cancel", response_model=ApiResponse)
async def cancel_booking(
    booking_id: str,
    payload: BookingCancelIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    booking = await Booking.get(PydanticObjectId(booking_id))
    if booking is None:
        raise HTTPException(404, "Booking not found")

    if str(booking.user) != str(user.id):
        raise HTTPException(403, "Not authorized")

    if booking.status in ("cancelled", "completed"):
        raise HTTPException(400, "Booking cannot be cancelled")

    booking.status = "cancelled"
    booking.cancellationReason = payload.reason or ""
    # BUG: BE-12 — always 100% refund. Should call calculate_refund() from
    # utils.pricing with booking.bookingDate + booking.startTime.
    booking.refundAmount = booking.totalAmount
    booking.refundPercentage = 100
    await booking.save()

    # Release the slot
    slot = await Slot.get(booking.slot)
    if slot is not None:
        slot.status = "available"
        slot.lockedBy = None
        slot.lockedAt = None
        slot.lockExpiresAt = None
        await slot.save()

    await Notification(
        user=user.id,
        type="booking_cancelled",
        title="Booking Cancelled",
        message=f"Your booking has been cancelled. Refund: INR {booking.refundAmount}",
        metadata={"bookingId": str(booking.id)},
    ).insert()

    # BUG: BE-15 — sync await again.
    await send_email(
        to=user.email,
        subject="Booking Cancelled - CourtSync",
        body=(
            f"Your booking for {booking.bookingDate} has been cancelled. "
            f"Refund of INR {booking.refundAmount} will be processed."
        ),
        type="booking_cancellation",
        metadata={"bookingId": str(booking.id)},
    )

    return ApiResponse(success=True, data={"booking": _booking_dict(booking)})


@router.post("/recurring", status_code=201, response_model=ApiResponse)
async def create_recurring(
    payload: RecurringBookingIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    source = await Slot.get(PydanticObjectId(payload.slotId))
    if source is None:
        raise HTTPException(404, "Slot not found")

    bookings: list[Booking] = []
    for i in range(payload.weeks):
        d = datetime.fromisoformat(source.date) + timedelta(days=i * 7)
        date_str = d.date().isoformat()

        slot = await Slot.find_one(
            Slot.court == source.court,
            Slot.date == date_str,
            Slot.startTime == source.startTime,
        )

        if slot is None:
            slot = Slot(
                court=source.court,
                venue=source.venue,
                date=date_str,
                startTime=source.startTime,
                endTime=source.endTime,
                price=source.price,
                basePrice=source.basePrice,
                status="booked",
            )
            await slot.insert()
        elif slot.status != "available":
            continue
        else:
            slot.status = "booked"
            await slot.save()

        booking = Booking(
            user=user.id,
            venue=source.venue,
            court=source.court,
            slot=slot.id,
            status="confirmed",
            totalAmount=slot.price,
            bookingDate=date_str,
            startTime=source.startTime,
            endTime=source.endTime,
            isRecurring=True,
            recurringWeeks=payload.weeks,
            recurringDay=payload.dayOfWeek,
            parentBooking=bookings[0].id if bookings else None,
        )
        await booking.insert()
        bookings.append(booking)

    return ApiResponse(
        success=True,
        data={"bookings": [_booking_dict(b) for b in bookings], "count": len(bookings)},
    )


# ──────────────────────────────────────────────────────────
# Serialisers
# ──────────────────────────────────────────────────────────


def _booking_dict(b: Booking) -> dict:
    return {
        "_id": str(b.id),
        "user": str(b.user),
        "venue": str(b.venue),
        "court": str(b.court),
        "slot": str(b.slot),
        "status": b.status,
        "totalAmount": b.totalAmount,
        "paymentStatus": b.paymentStatus,
        "bookingDate": b.bookingDate,
        "startTime": b.startTime,
        "endTime": b.endTime,
        "isRecurring": b.isRecurring,
        "recurringWeeks": b.recurringWeeks,
        "recurringDay": b.recurringDay,
        "parentBooking": str(b.parentBooking) if b.parentBooking else None,
        "refundAmount": b.refundAmount,
        "refundPercentage": b.refundPercentage,
        "notes": b.notes,
        "createdAt": b.createdAt.isoformat() if b.createdAt else None,
    }


def _shallow_venue(v: Venue | None) -> dict | None:
    if v is None:
        return None
    return {
        "_id": str(v.id),
        "name": v.name,
        "address": v.address.model_dump() if v.address else {},
        "photos": v.photos,
    }


def _shallow_court(c: Court | None) -> dict | None:
    if c is None:
        return None
    return {"_id": str(c.id), "name": c.name, "type": c.type}


def _shallow_slot(s: Slot | None) -> dict | None:
    if s is None:
        return None
    return {
        "_id": str(s.id),
        "date": s.date,
        "startTime": s.startTime,
        "endTime": s.endTime,
        "price": s.price,
    }
