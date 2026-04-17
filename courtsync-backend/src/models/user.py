from datetime import datetime
from typing import Literal

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import IndexModel


class UserPreferences(BaseModel):
    notifications: bool = True
    emailUpdates: bool = True


class User(Document):
    """Application user — player, owner, or admin.

    BUG: BE-01 — the `email` field has NO unique index, so the same address can
    register multiple times. Passwords are also stored as plaintext (see
    routes/auth.py). `bcrypt_context` is imported there but never invoked.
    """

    name: str = Field(..., max_length=100)
    email: str
    password: str = Field(..., min_length=6)
    phone: str = ""
    role: Literal["player", "owner", "admin"] = "player"
    avatar: str = ""
    isVerified: bool = False
    onboardingComplete: bool = False
    resetPasswordToken: str | None = None
    resetPasswordExpiry: datetime | None = None
    refreshToken: str | None = None
    preferences: UserPreferences = Field(default_factory=UserPreferences)
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "users"
        # BUG: BE-01 — intentionally no unique index on email.
        indexes = [
            IndexModel([("name", "text"), ("email", "text")], name="user_text"),
        ]
