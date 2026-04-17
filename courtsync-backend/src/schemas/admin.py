from typing import Literal

from pydantic import BaseModel


class AdminUserUpdateIn(BaseModel):
    role: Literal["player", "owner", "admin"] | None = None
    isVerified: bool | None = None


class AdminRoleChangeIn(BaseModel):
    role: Literal["player", "owner", "admin"]
