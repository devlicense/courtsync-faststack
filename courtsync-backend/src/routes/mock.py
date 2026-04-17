"""Mock-gateway + mock-email inspector endpoints.

The mock gateway deliberately signs successful responses, so an honest
client can verify them via `/api/payments/verify` — students who fix BE-11
will be able to use these values.
"""

import asyncio
import secrets
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from src.models import MockEmail
from src.schemas import ApiResponse
from src.utils import generate_signature


router = APIRouter(prefix="/api/mock", tags=["mock"])


@router.get("/payment", response_model=ApiResponse)
async def mock_payment_page(
    orderId: str = Query(...),
    amount: float = Query(...),
    currency: str = Query("INR"),
) -> ApiResponse:
    return ApiResponse(
        success=True,
        data={
            "orderId": orderId,
            "amount": amount,
            "currency": currency,
            "methods": ["card", "upi", "wallet", "net_banking"],
            "testCards": {"success": "4111111111111111", "failure": "4000000000000002"},
        },
    )


class MockPaymentIn(BaseModel):
    orderId: str
    method: Literal["card", "upi", "wallet", "net_banking"] = "card"
    cardNumber: str | None = None


@router.post("/payment/process", response_model=ApiResponse)
async def process_mock_payment(payload: MockPaymentIn) -> ApiResponse:
    is_success = payload.cardNumber != "4000000000000002"
    payment_id = f"pay_{secrets.token_hex(16)}"
    signature = generate_signature(payload.orderId, payment_id) if is_success else ""

    # Same artificial latency as the MERN mock, so student load tests behave
    # similarly on both stacks.
    await asyncio.sleep(0.5)

    return ApiResponse(
        success=is_success,
        data={
            "orderId": payload.orderId,
            "paymentId": payment_id,
            "status": "success" if is_success else "failed",
            "signature": signature,
            "method": payload.method,
        },
    )


@router.get("/emails", response_model=ApiResponse)
async def list_mock_emails(
    page: int = 1,
    limit: int = 20,
    to: str | None = None,
    type: str | None = None,
) -> ApiResponse:
    filter_dict: dict = {}
    if to:
        filter_dict["to"] = to
    if type:
        filter_dict["type"] = type

    emails = (
        await MockEmail.find(filter_dict)
        .sort([("createdAt", -1)])
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list()
    )
    total = await MockEmail.find(filter_dict).count()

    return ApiResponse(
        success=True,
        data={
            "emails": [
                {
                    "_id": str(e.id),
                    "to": e.to,
                    "from": e.from_,
                    "subject": e.subject,
                    "body": e.body,
                    "type": e.type,
                    "metadata": e.metadata,
                    "createdAt": e.createdAt.isoformat() if e.createdAt else None,
                }
                for e in emails
            ],
            "pagination": {"page": page, "limit": limit, "total": total},
        },
    )
