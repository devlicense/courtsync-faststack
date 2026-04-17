from typing import Any

from pydantic import BaseModel


class ApiResponse(BaseModel):
    """Standard envelope: every endpoint returns this shape."""

    success: bool
    data: Any | None = None
    message: str | None = None
