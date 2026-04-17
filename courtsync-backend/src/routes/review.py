"""Review routes.

Intentional bugs:
* BE-06 — review listings include isFlagged/isVisible=false entries.
* BE-08 — review text and profile inputs are stored raw (stored XSS).
* BE-16 — search passes `q` straight into a MongoDB $regex (ReDoS + regex
  injection).
"""

from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from src.dependencies import get_current_user
from src.models import Review, User
from src.schemas import ApiResponse, ReviewCreateIn, ReviewFlagIn, ReviewModerateIn


router = APIRouter(prefix="/api/reviews", tags=["reviews"])


@router.post("", status_code=201, response_model=ApiResponse)
async def create_review(
    payload: ReviewCreateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-08 — comment/name stored raw without sanitisation.
    review = Review(
        user=user.id,
        venue=PydanticObjectId(payload.venueId),
        booking=PydanticObjectId(payload.bookingId) if payload.bookingId else None,
        rating=payload.rating,
        comment=payload.comment,
    )
    await review.insert()
    return ApiResponse(success=True, data={"review": _review_dict(review)})


@router.get("/venue/{venue_id}", response_model=ApiResponse)
async def list_for_venue(
    venue_id: str,
    page: int = 1,
    limit: int = 10,
    sort: str = "-createdAt",
) -> ApiResponse:
    vid = PydanticObjectId(venue_id)

    field = sort.lstrip("-")
    direction = -1 if sort.startswith("-") else 1

    # BUG: BE-06 — no isVisible=true filter; hidden/flagged reviews surface.
    reviews = (
        await Review.find(Review.venue == vid)
        .sort([(field, direction)])
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list()
    )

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


@router.get("/search", response_model=ApiResponse)
async def search_reviews(q: str = Query("")) -> ApiResponse:
    # BUG: BE-16 — raw $regex with user input. ReDoS and regex injection.
    reviews = (
        await Review.find({"comment": {"$regex": q, "$options": "i"}}).limit(20).to_list()
    )
    return ApiResponse(success=True, data={"reviews": [_review_dict(r) for r in reviews]})


@router.post("/{review_id}/flag", response_model=ApiResponse)
async def flag_review(
    review_id: str,
    payload: ReviewFlagIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    review = await Review.get(PydanticObjectId(review_id))
    if review is None:
        raise HTTPException(404, "Review not found")
    review.isFlagged = True
    review.flaggedBy = user.id
    review.flagReason = payload.reason or ""
    await review.save()
    return ApiResponse(success=True, data={"review": _review_dict(review)})


@router.put("/{review_id}/moderate", response_model=ApiResponse)
async def moderate_review(
    review_id: str,
    payload: ReviewModerateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    review = await Review.get(PydanticObjectId(review_id))
    if review is None:
        raise HTTPException(404, "Review not found")

    if payload.action == "hide":
        review.isVisible = False
    elif payload.action == "approve":
        review.isFlagged = False
        review.isVisible = True

    review.moderatedBy = user.id
    review.moderationNote = payload.note or ""
    await review.save()
    return ApiResponse(success=True, data={"review": _review_dict(review)})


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
        "flagReason": r.flagReason,
        "createdAt": r.createdAt.isoformat() if r.createdAt else None,
    }
