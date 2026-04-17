from typing import Literal

from pydantic import BaseModel


class CourtCreateIn(BaseModel):
    venue: str | None = None  # allowed but usually inferred from URL
    name: str
    type: Literal["singles", "doubles", "multi"] = "doubles"
    surface: Literal["wooden", "synthetic", "cement", "mat"] = "synthetic"
    isActive: bool = True


class CourtUpdateIn(BaseModel):
    name: str | None = None
    type: Literal["singles", "doubles", "multi"] | None = None
    surface: Literal["wooden", "synthetic", "cement", "mat"] | None = None
    isActive: bool | None = None
