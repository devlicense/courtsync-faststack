from typing import Literal

from pydantic import BaseModel, Field


class ReviewCreateIn(BaseModel):
    venueId: str
    bookingId: str | None = None
    rating: int = Field(..., ge=1, le=5)
    comment: str = ""


class ReviewFlagIn(BaseModel):
    reason: str | None = None


class ReviewModerateIn(BaseModel):
    action: Literal["hide", "approve"]
    note: str | None = None
