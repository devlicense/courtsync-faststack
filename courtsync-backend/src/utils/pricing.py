"""Dynamic pricing and refund calculation.

BUG: BE-18 — `calculate_price` returns `base_price` unchanged. The peak-hour,
weekend and holiday multipliers described in the docstring are never applied.
The `calculate_refund` helper here is correct, but BE-12 means the cancel
route never actually calls it — it hardcodes 100%.
"""

from datetime import datetime

from src.models import Holiday


async def calculate_price(base_price: float, date: str, start_time: str) -> float:
    """Peak (5-9pm weekdays): 1.5x, weekends: 1.5x, peak+weekend: 2x, holidays: 2.5x.

    BUG: BE-18 — the function just returns the base price and ignores every
    modifier. Students should port this to multiply correctly and use the
    Holiday collection.
    """
    return base_price


def calculate_refund(total_amount: float, booking_date: str, start_time: str) -> dict:
    """Return `{refundAmount, refundPercentage}`. >24h: 100%, 12-24h: 50%, <12h: 0%."""
    booking_dt = datetime.fromisoformat(f"{booking_date}T{start_time}")
    hours_until = (booking_dt - datetime.utcnow()).total_seconds() / 3600

    if hours_until > 24:
        return {"refundAmount": total_amount, "refundPercentage": 100}
    if hours_until > 12:
        return {"refundAmount": total_amount * 0.5, "refundPercentage": 50}
    return {"refundAmount": 0, "refundPercentage": 0}
