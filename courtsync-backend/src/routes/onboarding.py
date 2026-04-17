from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import get_current_user
from src.models import Court, User, Venue
from src.schemas import ApiResponse, OnboardingCourtsIn, VenueCreateIn


router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


@router.post("/venue", status_code=201, response_model=ApiResponse)
async def create_venue(
    payload: VenueCreateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    venue = Venue(**payload.model_dump(), owner=user.id)
    await venue.insert()
    return ApiResponse(success=True, data={"venue": {"_id": str(venue.id), "name": venue.name}})


@router.post("/courts", status_code=201, response_model=ApiResponse)
async def create_courts(
    payload: OnboardingCourtsIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    venue = await Venue.get(PydanticObjectId(payload.venueId))
    if venue is None:
        raise HTTPException(404, "Venue not found")

    courts = [
        Court(venue=venue.id, name=c.name, type=c.type, surface=c.surface)
        for c in payload.courts
    ]
    await Court.insert_many(courts)

    return ApiResponse(
        success=True,
        data={
            "courts": [
                {"_id": str(c.id), "name": c.name, "type": c.type, "surface": c.surface}
                for c in courts
            ]
        },
    )


@router.post("/complete", response_model=ApiResponse)
async def complete_onboarding(
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    user.onboardingComplete = True
    user.role = "owner"
    await user.save()
    return ApiResponse(
        success=True,
        data={
            "user": {
                "_id": str(user.id),
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "onboardingComplete": user.onboardingComplete,
            }
        },
    )
