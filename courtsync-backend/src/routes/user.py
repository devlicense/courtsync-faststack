from datetime import date as date_cls
from typing import Annotated

from fastapi import APIRouter, Depends

from src.dependencies import get_current_user
from src.models import Booking, User
from src.schemas import ApiResponse


router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/profile", response_model=ApiResponse)
async def profile(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    return ApiResponse(
        success=True,
        data={
            "user": {
                "_id": str(user.id),
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "avatar": user.avatar,
                "phone": user.phone,
                "isVerified": user.isVerified,
            }
        },
    )


@router.get("/bookings/stats", response_model=ApiResponse)
async def booking_stats(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    today = date_cls.today().isoformat()

    upcoming = await Booking.find(
        Booking.user == user.id,
        {"status": {"$in": ["confirmed", "pending"]}},
        {"bookingDate": {"$gte": today}},
    ).count()
    total = await Booking.find(Booking.user == user.id).count()
    completed = await Booking.find(
        Booking.user == user.id, Booking.status == "completed"
    ).count()

    return ApiResponse(
        success=True,
        data={"upcoming": upcoming, "total": total, "completed": completed},
    )
