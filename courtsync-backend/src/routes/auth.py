"""Auth routes: register, login, forgot/reset password, profile.

Ported from `auth.routes.js`. Intentional bugs preserved:

* BE-01 — `email` has no unique index (models/user.py) and registration stores
  the plaintext password. Login compares with `==`. `bcrypt_context` is
  imported here but never invoked — that's the tell.
* BE-03 — access token TTL is 24h, no refresh rotation. The `/refresh`
  endpoint looks up users by a `refreshToken` field that is never actually
  populated at login.
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from jose import jwt
from passlib.context import CryptContext  # imported but not used — BE-01

from src.config import settings
from src.dependencies import get_current_user
from src.models import User
from src.schemas import (
    ApiResponse,
    ForgotPasswordIn,
    LoginIn,
    ProfileUpdateIn,
    RegisterIn,
    ResetPasswordIn,
)
from src.utils import send_email


router = APIRouter(prefix="/api/auth", tags=["auth"])


# BE-01: `bcrypt_context.hash()` and `.verify()` should be used below but
# the handlers deliberately skip them.
bcrypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _sign_access_token(user_id: str, role: str) -> str:
    # BUG: BE-03 — 24h access token, no refresh token issued.
    exp = datetime.utcnow() + timedelta(hours=settings.jwt_access_ttl_hours)
    return jwt.encode(
        {"userId": str(user_id), "role": role, "exp": exp},
        settings.jwt_secret,
        algorithm="HS256",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=ApiResponse)
async def register(payload: RegisterIn) -> ApiResponse:
    if not payload.name or not payload.email or not payload.password:
        raise HTTPException(400, "Name, email and password are required")

    # BUG: BE-01 — password stored as plaintext. `bcrypt_context.hash(...)`
    # is never called.
    user = User(
        name=payload.name,
        email=payload.email,
        password=payload.password,
        role=payload.role or "player",
    )
    await user.insert()

    token = _sign_access_token(str(user.id), user.role)

    await send_email(
        to=payload.email,
        subject="Welcome to CourtSync!",
        body=f"Hi {payload.name}, welcome to CourtSync! Start booking courts today.",
        type="welcome",
    )

    return ApiResponse(
        success=True,
        data={
            "user": {
                "_id": str(user.id),
                "name": user.name,
                "email": user.email,
                "role": user.role,
            },
            "token": token,
        },
    )


@router.post("/login", response_model=ApiResponse)
async def login(payload: LoginIn) -> ApiResponse:
    if not payload.email or not payload.password:
        raise HTTPException(400, "Email and password are required")

    user = await User.find_one(User.email == payload.email)
    if user is None:
        raise HTTPException(401, "Invalid credentials")

    # BUG: BE-01 — plaintext comparison. Should be
    # `bcrypt_context.verify(payload.password, user.password)`.
    if user.password != payload.password:
        raise HTTPException(401, "Invalid credentials")

    access_token = _sign_access_token(str(user.id), user.role)

    return ApiResponse(
        success=True,
        data={
            "user": {
                "_id": str(user.id),
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "avatar": user.avatar,
                "phone": user.phone,
            },
            "accessToken": access_token,
        },
    )


@router.post("/refresh", response_model=ApiResponse)
async def refresh_token() -> ApiResponse:
    # BUG: BE-03 — there is no refresh-token rotation; this endpoint can
    # never succeed because login never stores a refreshToken on the user.
    raise HTTPException(401, "No refresh token")


@router.post("/forgot-password", response_model=ApiResponse)
async def forgot_password(payload: ForgotPasswordIn) -> ApiResponse:
    user = await User.find_one(User.email == payload.email)
    if user is None:
        # don't reveal whether the email exists
        return ApiResponse(success=True, message="If email exists, reset link sent")

    raw_token = secrets.token_hex(32)
    user.resetPasswordToken = hashlib.sha256(raw_token.encode()).hexdigest()
    user.resetPasswordExpiry = datetime.utcnow() + timedelta(minutes=30)
    await user.save()

    reset_link = f"{settings.frontend_url}/reset-password/{raw_token}"

    await send_email(
        to=payload.email,
        subject="Password Reset - CourtSync",
        body=(
            f'<p>You requested a password reset for your CourtSync account.</p>'
            f'<p>Click the link below to reset your password:</p>'
            f'<p><a href="{reset_link}" style="color:#6366f1;font-weight:600;">{reset_link}</a></p>'
            f'<p>This link expires in 30 minutes. If you didn\'t request this, ignore this email.</p>'
        ),
        type="password_reset",
        metadata={"resetToken": raw_token, "resetLink": reset_link},
    )

    return ApiResponse(success=True, message="If email exists, reset link sent")


@router.post("/reset-password/{token}", response_model=ApiResponse)
async def reset_password(token: str, payload: ResetPasswordIn) -> ApiResponse:
    hashed = hashlib.sha256(token.encode()).hexdigest()

    user = await User.find_one(
        User.resetPasswordToken == hashed,
        User.resetPasswordExpiry > datetime.utcnow(),
    )
    if user is None:
        raise HTTPException(400, "Invalid or expired reset token")

    # BUG: BE-01 — still storing plaintext.
    user.password = payload.password
    user.resetPasswordToken = None
    user.resetPasswordExpiry = None
    await user.save()

    return ApiResponse(success=True, message="Password reset successful")


@router.get("/me", response_model=ApiResponse)
async def me(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    return ApiResponse(success=True, data={"user": _user_public(user)})


@router.put("/profile", response_model=ApiResponse)
async def update_profile(
    payload: ProfileUpdateIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    if payload.name is not None:
        user.name = payload.name
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.avatar is not None:
        user.avatar = payload.avatar
    await user.save()
    return ApiResponse(success=True, data={"user": _user_public(user)})


@router.post("/logout", response_model=ApiResponse)
async def logout(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    return ApiResponse(success=True, message="Logged out")


def _user_public(user: User) -> dict:
    return {
        "_id": str(user.id),
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "avatar": user.avatar,
        "phone": user.phone,
        "isVerified": user.isVerified,
        "onboardingComplete": user.onboardingComplete,
    }
