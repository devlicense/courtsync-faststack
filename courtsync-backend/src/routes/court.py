from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import require_role
from src.models import Court, User
from src.schemas import ApiResponse, CourtCreateIn, CourtUpdateIn


router = APIRouter(prefix="/api/courts", tags=["courts"])


@router.post("", status_code=201, response_model=ApiResponse)
async def create_court(
    payload: CourtCreateIn,
    user: Annotated[User, Depends(require_role("owner", "admin"))],
) -> ApiResponse:
    if payload.venue is None:
        raise HTTPException(400, "venue is required")

    court = Court(
        venue=PydanticObjectId(payload.venue),
        name=payload.name,
        type=payload.type,
        surface=payload.surface,
        isActive=payload.isActive,
    )
    await court.insert()
    return ApiResponse(success=True, data={"court": _court_dict(court)})


@router.put("/{court_id}", response_model=ApiResponse)
async def update_court(
    court_id: str,
    payload: CourtUpdateIn,
    user: Annotated[User, Depends(require_role("owner", "admin"))],
) -> ApiResponse:
    court = await Court.get(PydanticObjectId(court_id))
    if court is None:
        raise HTTPException(404, "Court not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(court, field, value)
    await court.save()
    return ApiResponse(success=True, data={"court": _court_dict(court)})


@router.delete("/{court_id}", response_model=ApiResponse)
async def delete_court(
    court_id: str,
    user: Annotated[User, Depends(require_role("owner", "admin"))],
) -> ApiResponse:
    court = await Court.get(PydanticObjectId(court_id))
    if court is None:
        raise HTTPException(404, "Court not found")
    court.isActive = False
    await court.save()
    return ApiResponse(success=True, message="Court deactivated")


def _court_dict(c: Court) -> dict:
    return {
        "_id": str(c.id),
        "venue": str(c.venue),
        "name": c.name,
        "type": c.type,
        "surface": c.surface,
        "isActive": c.isActive,
    }
