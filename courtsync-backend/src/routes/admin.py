"""Admin routes.

BUG: BE-14 — every endpoint here uses `Depends(get_current_user)` but NOT
`Depends(require_role("admin"))`. Any logged-in user can read admin stats and
promote themselves via PUT /admin/users/:id/role. `require_role` is imported
but never applied.
"""

from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from src.dependencies import get_current_user, require_role  # noqa: F401 — BE-14 tell
from src.models import Booking, Payment, Review, User, Venue
from src.schemas import ApiResponse, AdminRoleChangeIn, AdminUserUpdateIn


router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats", response_model=ApiResponse)
async def stats(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    total_users = await User.find_all().count()
    total_bookings = await Booking.find_all().count()
    total_venues = await Venue.find(Venue.isActive == True).count()  # noqa: E712

    revenue_agg = await Payment.aggregate(
        [
            {"$match": {"status": "completed"}},
            {"$group": {"_id": None, "total": {"$sum": "$amount"}}},
        ]
    ).to_list()
    total_revenue = revenue_agg[0]["total"] if revenue_agg else 0

    return ApiResponse(
        success=True,
        data={
            "totalUsers": total_users,
            "totalBookings": total_bookings,
            "totalVenues": total_venues,
            "totalRevenue": total_revenue,
        },
    )


@router.get("/revenue", response_model=ApiResponse)
async def revenue(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    data = await Payment.aggregate(
        [
            {"$match": {"status": "completed"}},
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
    return ApiResponse(success=True, data={"revenue": data})


@router.get("/bookings", response_model=ApiResponse)
async def bookings(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    data = await Booking.aggregate(
        [
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$createdAt"}
                    },
                    "count": {"$sum": 1},
                    "confirmed": {
                        "$sum": {"$cond": [{"$eq": ["$status", "confirmed"]}, 1, 0]}
                    },
                    "cancelled": {
                        "$sum": {"$cond": [{"$eq": ["$status", "cancelled"]}, 1, 0]}
                    },
                }
            },
            {"$sort": {"_id": 1}},
            {"$limit": 30},
        ]
    ).to_list()
    return ApiResponse(success=True, data={"bookings": data})


@router.get("/users", response_model=ApiResponse)
async def list_users(
    user: Annotated[User, Depends(get_current_user)],
    role: str | None = None,
    page: int = 1,
    limit: int = 20,
    search: str | None = None,
) -> ApiResponse:
    filter_dict: dict = {}
    if role:
        filter_dict["role"] = role
    if search:
        filter_dict["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"email": {"$regex": search, "$options": "i"}},
        ]

    users = (
        await User.find(filter_dict)
        .sort([("createdAt", -1)])
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list()
    )
    total = await User.find(filter_dict).count()

    return ApiResponse(
        success=True,
        data={
            "users": [_user_public(u) for u in users],
            "pagination": {"page": page, "limit": limit, "total": total},
        },
    )


@router.put("/users/{user_id}", response_model=ApiResponse)
async def update_user(
    user_id: str,
    payload: AdminUserUpdateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-14 — no admin role check.
    target = await User.get(PydanticObjectId(user_id))
    if target is None:
        raise HTTPException(404, "User not found")
    if payload.role is not None:
        target.role = payload.role
    if payload.isVerified is not None:
        target.isVerified = payload.isVerified
    await target.save()
    return ApiResponse(success=True, data={"user": _user_public(target)})


@router.put("/users/{user_id}/role", response_model=ApiResponse)
async def change_role(
    user_id: str,
    payload: AdminRoleChangeIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    # BUG: BE-14 — any logged-in user can promote themselves to admin.
    target = await User.get(PydanticObjectId(user_id))
    if target is None:
        raise HTTPException(404, "User not found")
    target.role = payload.role
    await target.save()
    return ApiResponse(success=True, data={"user": _user_public(target)})


@router.get("/reviews", response_model=ApiResponse)
async def list_flagged_reviews(
    user: Annotated[User, Depends(get_current_user)],
    flagged: str | None = Query(None),
) -> ApiResponse:
    filter_dict: dict = {"isFlagged": True} if flagged == "true" else {}
    reviews = (
        await Review.find(filter_dict).sort([("createdAt", -1)]).limit(50).to_list()
    )
    return ApiResponse(
        success=True,
        data=[
            {
                "_id": str(r.id),
                "user": str(r.user),
                "venue": str(r.venue),
                "rating": r.rating,
                "comment": r.comment,
                "isFlagged": r.isFlagged,
                "isVisible": r.isVisible,
                "flagReason": r.flagReason,
                "createdAt": r.createdAt.isoformat() if r.createdAt else None,
            }
            for r in reviews
        ],
    )


@router.put("/reviews/{review_id}/approve", response_model=ApiResponse)
async def approve_review(
    review_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    review = await Review.get(PydanticObjectId(review_id))
    if review is None:
        raise HTTPException(404, "Review not found")
    review.isFlagged = False
    review.isVisible = True
    review.moderatedBy = user.id
    await review.save()
    return ApiResponse(success=True, data={"review": {"_id": str(review.id)}})


@router.put("/reviews/{review_id}/hide", response_model=ApiResponse)
async def hide_review(
    review_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    review = await Review.get(PydanticObjectId(review_id))
    if review is None:
        raise HTTPException(404, "Review not found")
    review.isFlagged = False
    review.isVisible = False
    review.moderatedBy = user.id
    await review.save()
    return ApiResponse(success=True, data={"review": {"_id": str(review.id)}})


@router.get("/peak-hours", response_model=ApiResponse)
async def peak_hours(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    data = await Booking.aggregate(
        [
            {"$match": {"status": {"$in": ["confirmed", "completed"]}}},
            {"$group": {"_id": "$startTime", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
    ).to_list()
    return ApiResponse(success=True, data={"peakHours": data})


@router.get("/top-venues", response_model=ApiResponse)
async def top_venues(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    data = await Booking.aggregate(
        [
            {"$match": {"status": {"$in": ["confirmed", "completed"]}}},
            {
                "$group": {
                    "_id": "$venue",
                    "bookingCount": {"$sum": 1},
                    "revenue": {"$sum": "$totalAmount"},
                }
            },
            {"$sort": {"bookingCount": -1}},
            {"$limit": 10},
            {
                "$lookup": {
                    "from": "venues",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "venue",
                }
            },
            {"$unwind": "$venue"},
        ]
    ).to_list()
    return ApiResponse(success=True, data={"topVenues": data})


@router.get("/audit-logs", response_model=ApiResponse)
async def audit_logs(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    return ApiResponse(success=True, data={"logs": [], "total": 0})


@router.get("/webhooks", response_model=ApiResponse)
async def webhooks(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    return ApiResponse(success=True, data={"logs": [], "total": 0})


def _user_public(u: User) -> dict:
    return {
        "_id": str(u.id),
        "name": u.name,
        "email": u.email,
        "role": u.role,
        "avatar": u.avatar,
        "phone": u.phone,
        "isVerified": u.isVerified,
        "onboardingComplete": u.onboardingComplete,
        "createdAt": u.createdAt.isoformat() if u.createdAt else None,
    }
