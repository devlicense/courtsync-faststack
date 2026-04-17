"""Slot routes.

Intentional bugs:
* BE-09 — slot lock has a race condition (read-check-write, no atomic
  findAndModify-style guard).
* BE-13 — no Redis caching on slot availability queries.
"""

from datetime import datetime, timedelta
from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from src.dependencies import get_current_user, require_role
from src.models import Court, Slot, User, Venue
from src.schemas import ApiResponse, SlotGenerateIn
from src.utils import generate_slots


router = APIRouter(prefix="/api/slots", tags=["slots"])


@router.get("/court/{court_id}", response_model=ApiResponse)
async def slots_by_court(court_id: str, date: str = Query(...)) -> ApiResponse:
    # BUG: BE-13 — no Redis cache on this hot path.
    slots = (
        await Slot.find(Slot.court == PydanticObjectId(court_id), Slot.date == date)
        .sort([("startTime", 1)])
        .to_list()
    )
    return ApiResponse(success=True, data={"slots": [_slot_dict(s) for s in slots]})


@router.get("/venue/{venue_id}", response_model=ApiResponse)
async def slots_by_venue(
    venue_id: str,
    startDate: str = Query(...),
    endDate: str | None = None,
) -> ApiResponse:
    filter_dict: dict = {
        "venue": PydanticObjectId(venue_id),
        "date": {"$gte": startDate},
    }
    if endDate:
        filter_dict["date"]["$lte"] = endDate

    slots = await Slot.find(filter_dict).sort([("date", 1), ("startTime", 1)]).to_list()
    return ApiResponse(success=True, data={"slots": [_slot_dict(s) for s in slots]})


@router.post("/generate", status_code=201, response_model=ApiResponse)
async def generate(
    payload: SlotGenerateIn,
    user: Annotated[User, Depends(require_role("owner", "admin"))],
) -> ApiResponse:
    court = await Court.get(PydanticObjectId(payload.courtId))
    if court is None:
        raise HTTPException(404, "Court not found")
    venue = await Venue.get(court.venue)
    if venue is None:
        raise HTTPException(404, "Venue not found")

    slots = await generate_slots(court, venue, payload.startDate, payload.endDate)
    if slots:
        await Slot.insert_many([Slot(**s) for s in slots])

    return ApiResponse(success=True, data={"slots": slots, "count": len(slots)})


@router.post("/{slot_id}/lock", response_model=ApiResponse)
async def lock_slot(
    slot_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-09 — race condition. Two concurrent callers will both see the
    # slot as available and both succeed. A correct fix uses an atomic
    # update_one({ _id, status: 'available' }, { $set: status='locked', ... })
    # and branches on matched_count.
    slot = await Slot.get(PydanticObjectId(slot_id))
    if slot is None:
        raise HTTPException(404, "Slot not found")
    if slot.status != "available":
        raise HTTPException(409, "Slot is not available")

    slot.status = "locked"
    slot.lockedBy = user.id
    slot.lockedAt = datetime.utcnow()
    slot.lockExpiresAt = datetime.utcnow() + timedelta(minutes=5)
    await slot.save()

    return ApiResponse(
        success=True,
        data={"slot": _slot_dict(slot), "lockExpiresAt": slot.lockExpiresAt.isoformat()},
    )


def _slot_dict(s: Slot) -> dict:
    return {
        "_id": str(s.id),
        "court": str(s.court),
        "venue": str(s.venue),
        "date": s.date,
        "startTime": s.startTime,
        "endTime": s.endTime,
        "price": s.price,
        "basePrice": s.basePrice,
        "status": s.status,
        "lockedBy": str(s.lockedBy) if s.lockedBy else None,
        "lockExpiresAt": s.lockExpiresAt.isoformat() if s.lockExpiresAt else None,
    }
