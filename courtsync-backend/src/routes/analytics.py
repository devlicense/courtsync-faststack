"""Owner analytics routes."""

from typing import Annotated

from fastapi import APIRouter, Depends

from src.dependencies import get_current_user
from src.models import Booking, Payment, Slot, User, Venue
from src.schemas import ApiResponse


router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/owner/revenue", response_model=ApiResponse)
async def owner_revenue(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    venues = await Venue.find(Venue.owner == user.id).to_list()
    venue_ids = [v.id for v in venues]

    data = await Payment.aggregate(
        [
            {
                "$lookup": {
                    "from": "bookings",
                    "localField": "booking",
                    "foreignField": "_id",
                    "as": "booking",
                }
            },
            {"$unwind": "$booking"},
            {"$match": {"booking.venue": {"$in": venue_ids}, "status": "completed"}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$createdAt"}
                    },
                    "total": {"$sum": "$amount"},
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
            {"$limit": 30},
        ]
    ).to_list()

    total_revenue = sum(r["total"] for r in data)
    return ApiResponse(
        success=True, data={"revenue": data, "totalRevenue": total_revenue}
    )


@router.get("/owner/bookings", response_model=ApiResponse)
async def owner_bookings(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    venues = await Venue.find(Venue.owner == user.id).to_list()
    venue_ids = [v.id for v in venues]

    data = await Booking.aggregate(
        [
            {"$match": {"venue": {"$in": venue_ids}}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$createdAt"}
                    },
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
            {"$limit": 30},
        ]
    ).to_list()
    return ApiResponse(success=True, data={"bookings": data})


@router.get("/owner/peak-hours", response_model=ApiResponse)
async def owner_peak_hours(
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    venues = await Venue.find(Venue.owner == user.id).to_list()
    venue_ids = [v.id for v in venues]

    data = await Booking.aggregate(
        [
            {
                "$match": {
                    "venue": {"$in": venue_ids},
                    "status": {"$in": ["confirmed", "completed"]},
                }
            },
            {
                "$group": {
                    "_id": {"hour": "$startTime", "day": {"$dayOfWeek": "$createdAt"}},
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"count": -1}},
        ]
    ).to_list()
    return ApiResponse(success=True, data={"peakHours": data})


@router.get("/owner/occupancy", response_model=ApiResponse)
async def owner_occupancy(
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    venues = await Venue.find(Venue.owner == user.id).to_list()
    venue_ids = [v.id for v in venues]

    total = await Slot.find({"venue": {"$in": venue_ids}}).count()
    booked = await Slot.find({"venue": {"$in": venue_ids}, "status": "booked"}).count()
    rate = round(booked / total * 100, 1) if total else 0

    return ApiResponse(
        success=True,
        data={"totalSlots": total, "bookedSlots": booked, "occupancyRate": rate},
    )


@router.get("/owner/venues", response_model=ApiResponse)
async def owner_venues(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    venues = await Venue.find(
        Venue.owner == user.id, Venue.isActive == True  # noqa: E712
    ).to_list()
    return ApiResponse(
        success=True,
        data={
            "venues": [
                {
                    "_id": str(v.id),
                    "name": v.name,
                    "address": v.address.model_dump() if v.address else {},
                    "photos": v.photos,
                    "basePrice": v.basePrice,
                    "avgRating": v.avgRating,
                    "totalBookings": v.totalBookings,
                }
                for v in venues
            ]
        },
    )
