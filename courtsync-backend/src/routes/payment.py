"""Payment routes (mock gateway).

Intentional bugs:
* BE-11 — `/verify` and `/webhook` blindly trust the gateway signature. The
  `verify_signature` helper is imported but never called.
* BE-24 — split payments' `expiresAt` is never enforced; expired splits
  linger forever.
"""

import secrets
from datetime import datetime, timedelta
from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import get_current_user
from src.models import Booking, Notification, Payment, SplitPayment, User
from src.schemas import (
    ApiResponse,
    PaymentOrderIn,
    PaymentRefundIn,
    PaymentVerifyIn,
    PaymentWebhookIn,
    SplitPaymentIn,
)
from src.utils import generate_signature, send_email, verify_signature  # noqa: F401 — BE-11 tell


router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.post("/create-order", status_code=201, response_model=ApiResponse)
async def create_order(
    payload: PaymentOrderIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    booking = await Booking.get(PydanticObjectId(payload.bookingId))
    if booking is None:
        raise HTTPException(404, "Booking not found")

    order_id = f"order_{secrets.token_hex(16)}"

    payment = Payment(
        booking=booking.id,
        user=user.id,
        amount=booking.totalAmount,
        method=payload.method or "card",
        gatewayOrderId=order_id,
        status="pending",
    )
    await payment.insert()

    return ApiResponse(
        success=True,
        data={
            "orderId": order_id,
            "amount": booking.totalAmount,
            "currency": "INR",
            "paymentId": str(payment.id),
        },
    )


@router.post("/verify", response_model=ApiResponse)
async def verify_payment(
    payload: PaymentVerifyIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    payment = await Payment.find_one(Payment.gatewayOrderId == payload.gateway_order_id)
    if payment is None:
        raise HTTPException(404, "Payment not found")

    # BUG: BE-11 — no call to verify_signature(). Any string is accepted.
    payment.status = "completed"
    payment.gatewayPaymentId = payload.gateway_payment_id
    payment.gatewaySignature = payload.gateway_signature
    await payment.save()

    booking = await Booking.get(payment.booking)
    if booking is not None:
        booking.status = "confirmed"
        booking.paymentStatus = "paid"
        await booking.save()

    await Notification(
        user=user.id,
        type="payment_success",
        title="Payment Successful",
        message=f"Payment of INR {payment.amount} completed successfully.",
        metadata={"paymentId": str(payment.id)},
    ).insert()

    await send_email(
        to=user.email,
        subject="Payment Confirmation - CourtSync",
        body=f"Your payment of INR {payment.amount} has been confirmed.",
        type="payment_receipt",
        metadata={"paymentId": str(payment.id)},
    )

    return ApiResponse(success=True, data={"payment": _payment_dict(payment)})


@router.post("/webhook", response_model=ApiResponse)
async def webhook(payload: PaymentWebhookIn) -> ApiResponse:
    # BUG: BE-11 — webhook endpoint has no auth, no signature check. Should
    # verify with an X-Payment-Signature header.
    payment = await Payment.find_one(Payment.gatewayOrderId == payload.order_id)
    if payment is None:
        raise HTTPException(404, "Payment not found")

    payment.status = "completed" if payload.status == "success" else "failed"
    payment.gatewayPaymentId = payload.payment_id
    await payment.save()

    if payload.status == "success":
        booking = await Booking.get(payment.booking)
        if booking is not None:
            booking.status = "confirmed"
            booking.paymentStatus = "paid"
            await booking.save()

    return ApiResponse(success=True, message="Webhook processed")


@router.post("/{payment_id}/refund", response_model=ApiResponse)
async def refund(
    payment_id: str,
    payload: PaymentRefundIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    payment = await Payment.get(PydanticObjectId(payment_id))
    if payment is None:
        raise HTTPException(404, "Payment not found")

    refund_amount = payload.amount or payment.amount

    payment.status = "refunded"
    payment.refundAmount = refund_amount
    payment.refundId = f"refund_{secrets.token_hex(8)}"
    await payment.save()

    return ApiResponse(success=True, data={"payment": _payment_dict(payment)})


@router.post("/split", status_code=201, response_model=ApiResponse)
async def split_payment(
    payload: SplitPaymentIn,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    if not (1 <= len(payload.participants) <= 3):
        raise HTTPException(400, "Split requires 2-4 players total (1-3 friends)")

    booking = await Booking.get(PydanticObjectId(payload.bookingId))
    if booking is None:
        raise HTTPException(404, "Booking not found")

    split_count = len(payload.participants) + 1
    per_person = -(-booking.totalAmount // split_count)  # ceil

    sp = SplitPayment(
        booking=booking.id,
        initiator=user.id,
        totalAmount=booking.totalAmount,
        splitCount=split_count,
        perPersonAmount=per_person,
        participants=[
            {
                "email": p.email,
                "user": PydanticObjectId(p.userId) if p.userId else None,
                "status": "pending",
            }
            for p in payload.participants
        ],
        status="pending",
        # BUG: BE-24 — set, but nothing ever flips expired splits to
        # 'expired'. No scheduler, no on-read check.
        expiresAt=datetime.utcnow() + timedelta(minutes=30),
    )
    await sp.insert()

    for p in payload.participants:
        await send_email(
            to=p.email,
            subject="Split Payment Invite - CourtSync",
            body=(
                f"You've been invited to split a booking. "
                f"Your share: INR {per_person}. Pay within 30 minutes."
            ),
            type="split_payment_invite",
            metadata={"splitPaymentId": str(sp.id)},
        )

    return ApiResponse(success=True, data={"splitPayment": _split_dict(sp)})


@router.get("/split/{split_id}", response_model=ApiResponse)
async def get_split(
    split_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    sp = await SplitPayment.get(PydanticObjectId(split_id))
    if sp is None:
        raise HTTPException(404, "Split payment not found")
    return ApiResponse(success=True, data={"splitPayment": _split_dict(sp)})


def _payment_dict(p: Payment) -> dict:
    return {
        "_id": str(p.id),
        "booking": str(p.booking),
        "user": str(p.user),
        "amount": p.amount,
        "currency": p.currency,
        "status": p.status,
        "method": p.method,
        "gatewayOrderId": p.gatewayOrderId,
        "gatewayPaymentId": p.gatewayPaymentId,
        "refundAmount": p.refundAmount,
        "createdAt": p.createdAt.isoformat() if p.createdAt else None,
    }


def _split_dict(sp: SplitPayment) -> dict:
    return {
        "_id": str(sp.id),
        "booking": str(sp.booking),
        "initiator": str(sp.initiator),
        "totalAmount": sp.totalAmount,
        "splitCount": sp.splitCount,
        "perPersonAmount": sp.perPersonAmount,
        "participants": [
            {
                "email": p.email,
                "user": str(p.user) if p.user else None,
                "status": p.status,
                "paidAt": p.paidAt.isoformat() if p.paidAt else None,
            }
            for p in sp.participants
        ],
        "status": sp.status,
        "expiresAt": sp.expiresAt.isoformat() if sp.expiresAt else None,
    }
