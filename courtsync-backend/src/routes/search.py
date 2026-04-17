"""Search routes.

Intentional bugs:
* BE-23 — `lat`, `lng`, `radius` query parameters are accepted but ignored.
  There's no 2dsphere index on the Venue.location field.
* BE-25 — no rate limiting on this public endpoint.
"""

from fastapi import APIRouter, Query

from src.models import Venue
from src.schemas import ApiResponse


router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("/venues", response_model=ApiResponse)
async def search_venues(
    q: str | None = None,
    city: str | None = None,
    lat: float | None = None,  # BE-23 — accepted but ignored
    lng: float | None = None,
    radius: float | None = None,
    minPrice: float | None = None,
    maxPrice: float | None = None,
    amenities: str | None = None,
    sort: str = "-avgRating",
    page: int = 1,
    limit: int = 10,
) -> ApiResponse:
    # BUG: BE-25 — no rate limiting on this unauthenticated endpoint; the
    # `limit` query param is not clamped either.
    filter_dict: dict = {"isActive": True}

    if q:
        filter_dict["name"] = {"$regex": q, "$options": "i"}

    if city:
        filter_dict["address.city"] = {"$regex": city, "$options": "i"}

    if minPrice is not None or maxPrice is not None:
        bp: dict = {}
        if minPrice is not None:
            bp["$gte"] = minPrice
        if maxPrice is not None:
            bp["$lte"] = maxPrice
        filter_dict["basePrice"] = bp

    if amenities:
        filter_dict["amenities"] = {"$all": amenities.split(",")}

    # BUG: BE-23 — lat/lng/radius are accepted but never used in the filter
    # because the model has no 2dsphere index.

    field = sort.lstrip("-")
    direction = -1 if sort.startswith("-") else 1
    skip = (page - 1) * limit

    venues = (
        await Venue.find(filter_dict)
        .sort([(field, direction)])
        .skip(skip)
        .limit(limit)
        .to_list()
    )
    total = await Venue.find(filter_dict).count()

    return ApiResponse(
        success=True,
        data={
            "venues": [
                {
                    "_id": str(v.id),
                    "name": v.name,
                    "description": v.description,
                    "address": v.address.model_dump() if v.address else {},
                    "photos": v.photos,
                    "amenities": v.amenities,
                    "basePrice": v.basePrice,
                    "avgRating": v.avgRating,
                    "totalReviews": v.totalReviews,
                }
                for v in venues
            ],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit if limit else 0,
            },
        },
    )


@router.get("/similar/{venue_id}", response_model=ApiResponse)
async def similar_venues(venue_id: str) -> ApiResponse:
    return ApiResponse(success=True, data={"venues": []})
