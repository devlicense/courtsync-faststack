"""Wallet routes.

BUG: BE-20 — wallet is a façade. There is no WalletTransaction model and the
balance always returns 0. Topup returns a fake transaction and doesn't
persist.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import get_current_user
from src.models import User
from src.schemas import ApiResponse, WalletTopupIn


router = APIRouter(prefix="/api/wallet", tags=["wallet"])


@router.get("", response_model=ApiResponse)
async def get_wallet(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    # BUG: BE-20 — hardcoded empty wallet.
    return ApiResponse(success=True, data={"balance": 0, "transactions": []})


@router.post("/topup", response_model=ApiResponse)
async def topup(
    payload: WalletTopupIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    if payload.amount <= 0:
        raise HTTPException(400, "Invalid amount")

    # BUG: BE-20 — nothing is persisted.
    return ApiResponse(
        success=True,
        data={
            "balance": payload.amount,
            "transaction": {
                "type": "credit",
                "amount": payload.amount,
                "description": "Wallet top-up",
                "createdAt": datetime.utcnow().isoformat(),
            },
        },
    )
