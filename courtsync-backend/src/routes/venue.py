"""Venue routes.

Intentional bugs:
* BE-02 — POST/PUT/DELETE `/api/venues` have no role guard. Any authenticated
  user can create/edit/delete any venue. `require_role` is imported but
  never actually applied.
* BE-05 — the city query parameter is ignored; the filter is hardcoded to
  'Mumbai'.
* BE-08 — `name` filter uses raw user input in a regex.
* BE-17 — offset-based pagination only; no cursor option.
"""

from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from src.dependencies import get_current_user, require_role  # noqa: F401 — BE-02 tell
from src.models import Court, Review, Slot, User, Venue
from src.schemas import ApiResponse, VenueCreateIn, VenueUpdateIn
from src.schemas.court import CourtCreateIn


router = APIRouter(prefix="/api/venues", tags=["venues"])


@router.get("", response_model=ApiResponse)
async def list_venues(
    city: str | None = None,
    minPrice: float | None = None,
    maxPrice: float | None = None,
    amenities: str | None = None,
    search: str | None = None,
    page: int = 1,
    limit: int = 10,
    sort: str = "-createdAt",
) -> ApiResponse:
    filter_dict: dict = {"isActive": True}

    if search:
        # BUG: BE-08 — raw user input used as MongoDB $regex.
        filter_dict["name"] = {"$regex": search, "$options": "i"}

    if city:
        # BUG: BE-05 — hardcoded to Mumbai, ignores the `city` query param.
        filter_dict["address.city"] = "Mumbai"

    if minPrice is not None or maxPrice is not None:
        bp: dict = {}
        if minPrice is not None:
            bp["$gte"] = minPrice
        if maxPrice is not None:
            bp["$lte"] = maxPrice
        filter_dict["basePrice"] = bp

    if amenities:
        filter_dict["amenities"] = {"$all": amenities.split(",")}

    skip = (page - 1) * limit

    # BUG: BE-17 — skip/limit pagination.
    sort_field = sort.lstrip("-")
    sort_direction = -1 if sort.startswith("-") else 1

    query = Venue.find(filter_dict).sort([(sort_field, sort_direction)]).skip(skip).limit(limit)
    venues = await query.to_list()
    total = await Venue.find(filter_dict).count()

    return ApiResponse(
        success=True,
        data={
            "venues": [_venue_dict(v) for v in venues],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "pages": (total + limit - 1) // limit if limit else 0,
            },
        },
    )


@router.get("/{venue_id}", response_model=ApiResponse)
async def get_venue(venue_id: str) -> ApiResponse:
    venue = await Venue.get(PydanticObjectId(venue_id))
    if venue is None:
        raise HTTPException(404, "Venue not found")

    # BUG: BE-06 — includes flagged/hidden reviews in avg & list.
    all_reviews = await Review.find(Review.venue == venue.id).to_list()
    avg = sum(r.rating for r in all_reviews) / len(all_reviews) if all_reviews else 0

    recent = (
        await Review.find(Review.venue == venue.id)
        .sort([("createdAt", -1)])
        .limit(10)
        .to_list()
    )

    venue.avgRating = avg
    venue.totalReviews = len(all_reviews)
    await venue.save()

    courts = await Court.find(Court.venue == venue.id, Court.isActive == True).to_list()  # noqa: E712

    return ApiResponse(
        success=True,
        data={
            "venue": _venue_dict(venue),
            "reviews": [_review_dict(r) for r in recent],
            "courts": [_court_dict(c) for c in courts],
        },
    )


@router.post("", status_code=201, response_model=ApiResponse)
async def create_venue(
    payload: VenueCreateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-02 — no `Depends(require_role("owner", "admin"))` here. Any
    # logged-in user can create a venue.
    data = payload.model_dump()
    venue = Venue(**data, owner=user.id)
    await venue.insert()
    return ApiResponse(success=True, data={"venue": _venue_dict(venue)})


@router.put("/{venue_id}", response_model=ApiResponse)
async def update_venue(
    venue_id: str,
    payload: VenueUpdateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-02 — no role guard and no owner check.
    venue = await Venue.get(PydanticObjectId(venue_id))
    if venue is None:
        raise HTTPException(404, "Venue not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(venue, field, value)
    await venue.save()
    return ApiResponse(success=True, data={"venue": _venue_dict(venue)})


@router.delete("/{venue_id}", response_model=ApiResponse)
async def delete_venue(
    venue_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-02 — no role guard and no owner check.
    venue = await Venue.get(PydanticObjectId(venue_id))
    if venue is None:
        raise HTTPException(404, "Venue not found")
    venue.isActive = False
    await venue.save()
    return ApiResponse(success=True, message="Venue deactivated")


@router.get("/{venue_id}/courts", response_model=ApiResponse)
async def list_venue_courts(venue_id: str) -> ApiResponse:
    courts = await Court.find(
        Court.venue == PydanticObjectId(venue_id), Court.isActive == True  # noqa: E712
    ).to_list()
    return ApiResponse(success=True, data=[_court_dict(c) for c in courts])


@router.post("/{venue_id}/courts", status_code=201, response_model=ApiResponse)
async def add_venue_court(
    venue_id: str,
    payload: CourtCreateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    court = Court(
        venue=PydanticObjectId(venue_id),
        name=payload.name,
        type=payload.type,
        surface=payload.surface,
        isActive=payload.isActive,
    )
    await court.insert()
    return ApiResponse(success=True, data={"court": _court_dict(court)})


@router.delete("/{venue_id}/courts/{court_id}", response_model=ApiResponse)
async def delete_venue_court(
    venue_id: str,
    court_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    court = await Court.get(PydanticObjectId(court_id))
    if court is None:
        raise HTTPException(404, "Court not found")
    court.isActive = False
    await court.save()
    return ApiResponse(success=True, message="Court deactivated")


@router.post("/{venue_id}/slots/generate", status_code=201, response_model=ApiResponse)
async def generate_venue_slots(
    venue_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    from datetime import date as d, timedelta
    from src.utils import generate_slots

    venue = await Venue.get(PydanticObjectId(venue_id))
    if venue is None:
        raise HTTPException(404, "Venue not found")

    courts = await Court.find(
        Court.venue == venue.id, Court.isActive == True  # noqa: E712
    ).to_list()
    if not courts:
        raise HTTPException(400, "No courts found for this venue")

    today = d.today()
    start_date = today.isoformat()
    end_date = (today + timedelta(days=7)).isoformat()

    all_slots: list[dict] = []
    for court in courts:
        slots = await generate_slots(court, venue, start_date, end_date)
        all_slots.extend(slots)

    if all_slots:
        await Slot.insert_many([Slot(**s) for s in all_slots])

    return ApiResponse(
        success=True,
        data={"slots": all_slots, "count": len(all_slots)},
    )


@router.get("/{venue_id}/reviews", response_model=ApiResponse)
async def venue_reviews(venue_id: str, page: int = 1, limit: int = 20) -> ApiResponse:
    vid = PydanticObjectId(venue_id)

    reviews = (
        await Review.find(Review.venue == vid)
        .sort([("createdAt", -1)])
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list()
    )

    # BUG: BE-06 — includes hidden & flagged reviews in the avg.
    all_reviews = await Review.find(Review.venue == vid).to_list()
    total = len(all_reviews)
    avg = sum(r.rating for r in all_reviews) / total if total else 0

    return ApiResponse(
        success=True,
        data={
            "reviews": [_review_dict(r) for r in reviews],
            "avgRating": round(avg * 10) / 10,
            "total": total,
            "pagination": {"page": page, "limit": limit, "total": total},
        },
    )


# ──────────────────────────────────────────────────────────
# Serialisers
# ──────────────────────────────────────────────────────────


def _venue_dict(v: Venue) -> dict:
    return {
        "_id": str(v.id),
        "name": v.name,
        "description": v.description,
        "owner": str(v.owner),
        "address": v.address.model_dump() if v.address else {},
        "location": v.location.model_dump() if v.location else {},
        "phone": v.phone,
        "email": v.email,
        "photos": v.photos,
        "amenities": v.amenities,
        "operatingHours": v.operatingHours.model_dump() if v.operatingHours else {},
        "basePrice": v.basePrice,
        "isActive": v.isActive,
        "avgRating": v.avgRating,
        "totalReviews": v.totalReviews,
        "totalBookings": v.totalBookings,
        "createdAt": v.createdAt.isoformat() if v.createdAt else None,
    }


def _court_dict(c: Court) -> dict:
    return {
        "_id": str(c.id),
        "venue": str(c.venue),
        "name": c.name,
        "type": c.type,
        "surface": c.surface,
        "isActive": c.isActive,
    }


def _review_dict(r: Review) -> dict:
    return {
        "_id": str(r.id),
        "user": str(r.user),
        "venue": str(r.venue),
        "booking": str(r.booking) if r.booking else None,
        "rating": r.rating,
        "comment": r.comment,
        "isVisible": r.isVisible,
        "isFlagged": r.isFlagged,
        "createdAt": r.createdAt.isoformat() if r.createdAt else None,
    }
