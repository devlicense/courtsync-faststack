from typing import Literal

from pydantic import BaseModel, Field


class RegisterIn(BaseModel):
    name: str
    email: str
    password: str = Field(..., min_length=6)
    role: Literal["player", "owner", "admin"] | None = None


class LoginIn(BaseModel):
    email: str
    password: str


class ForgotPasswordIn(BaseModel):
    email: str


class ResetPasswordIn(BaseModel):
    password: str = Field(..., min_length=6)


class ProfileUpdateIn(BaseModel):
    name: str | None = None
    phone: str | None = None
    avatar: str | None = None
