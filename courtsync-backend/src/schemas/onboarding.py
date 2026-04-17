from typing import Literal

from pydantic import BaseModel


class CourtInput(BaseModel):
    name: str
    type: Literal["singles", "doubles", "multi"] = "doubles"
    surface: Literal["wooden", "synthetic", "cement", "mat"] = "synthetic"


class OnboardingCourtsIn(BaseModel):
    venueId: str
    courts: list[CourtInput]
