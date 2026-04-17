"""Auth dependencies: parse Bearer token → User, enforce roles."""

from typing import Annotated

from beanie import PydanticObjectId
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from src.config import settings
from src.models import User


_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> User:
    """Resolve the authenticated user from the Authorization header.

    Matches the Express `authenticate` middleware: returns 401 for any
    missing/invalid/expired token.
    """
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No token provided")

    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        ) from None

    user_id = payload.get("userId")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    try:
        user = await User.get(PydanticObjectId(user_id))
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from None

    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return user


async def try_get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> User | None:
    """Optional-auth variant used by public routes that adapt their response."""
    if creds is None or not creds.credentials:
        return None
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
        user = await User.get(PydanticObjectId(payload["userId"]))
        return user
    except Exception:  # noqa: BLE001
        return None


def require_role(*roles: str):
    """Factory: FastAPI dependency that 403s if current user lacks any role.

    Usage: `Depends(require_role("owner", "admin"))`.
    """

    async def _dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        # NOTE: mirrors the Express `authorize` helper. Loose-equality check
        # is preserved in Python via `==` on Literal strings.
        if not any(user.role == role for role in roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized for this action",
            )
        return user

    return _dependency
