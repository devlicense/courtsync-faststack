from typing import Any

from pydantic import BaseModel, Field


class VenueAddressIn(BaseModel):
    street: str
    city: str
    state: str
    zipCode: str


class VenueOperatingHoursIn(BaseModel):
    open: str = "06:00"
    close: str = "22:00"


class VenueCreateIn(BaseModel):
    name: str
    description: str = ""
    address: VenueAddressIn
    location: dict[str, Any] | None = None
    phone: str = ""
    email: str = ""
    photos: list[str] = Field(default_factory=list)
    amenities: list[str] = Field(default_factory=list)
    operatingHours: VenueOperatingHoursIn = Field(default_factory=VenueOperatingHoursIn)
    basePrice: float = Field(..., ge=0)


class VenueUpdateIn(BaseModel):
    name: str | None = None
    description: str | None = None
    address: VenueAddressIn | None = None
    location: dict[str, Any] | None = None
    phone: str | None = None
    email: str | None = None
    photos: list[str] | None = None
    amenities: list[str] | None = None
    operatingHours: VenueOperatingHoursIn | None = None
    basePrice: float | None = None
    isActive: bool | None = None
    isUnderMaintenance: bool | None = None
