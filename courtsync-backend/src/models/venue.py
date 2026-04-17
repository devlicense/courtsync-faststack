from datetime import datetime
from typing import Literal

from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from pymongo import IndexModel


class VenueAddress(BaseModel):
    street: str
    city: str
    state: str
    zipCode: str


class VenueLocation(BaseModel):
    # GeoJSON Point — [longitude, latitude]
    type: Literal["Point"] = "Point"
    coordinates: list[float] = Field(default_factory=lambda: [0.0, 0.0])


class VenueOperatingHours(BaseModel):
    open: str = "06:00"
    close: str = "22:00"


class Venue(Document):
    """A bookable venue. Owned by a User with role=owner.

    BUG: BE-23 — there is no 2dsphere index on `location`, so geospatial
    queries never return results. The search route pretends to support
    lat/lng/radius but silently falls back to a city-name regex.
    """

    name: str = Field(..., max_length=200)
    description: str = ""
    owner: PydanticObjectId
    address: VenueAddress
    location: VenueLocation = Field(default_factory=VenueLocation)
    phone: str = ""
    email: str = ""
    photos: list[str] = Field(default_factory=list)
    amenities: list[str] = Field(default_factory=list)
    operatingHours: VenueOperatingHours = Field(default_factory=VenueOperatingHours)
    basePrice: float = Field(..., ge=0)
    isActive: bool = True
    isUnderMaintenance: bool = False
    avgRating: float = 0.0
    totalReviews: int = 0
    totalBookings: int = 0
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "venues"
        indexes = [
            IndexModel([("name", "text"), ("description", "text")], name="venue_text"),
            # BUG: BE-23 — no 2dsphere index on `location`.
        ]
