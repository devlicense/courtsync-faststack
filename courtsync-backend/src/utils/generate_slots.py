"""Generate bookable slots for a court across a date range.

BUG: BE-04 — this helper only processes `start_date` (no outer loop over the
range) and produces overlapping time windows: `start_time = HH:00`, `end_time
= HH+1:30`. Every two-hour range overlaps its neighbour.
"""

from src.utils.pricing import calculate_price


async def generate_slots(
    court,
    venue,
    start_date: str,
    end_date: str,
    duration: int = 60,
) -> list[dict]:
    slots: list[dict] = []

    open_hour = int(venue.operatingHours.open.split(":")[0])
    close_hour = int(venue.operatingHours.close.split(":")[0])

    # BUG: BE-04 — we only ever generate slots for `start_date`; `end_date`
    # is received but ignored, and overlapping end times are produced.
    date = start_date

    for hour in range(open_hour, close_hour):
        start_time = f"{hour:02d}:00"
        end_time = f"{hour + 1}:30"  # BUG: BE-04 — not zero-padded, overlaps next slot

        price = await calculate_price(venue.basePrice, date, start_time)

        slots.append({
            "court": court.id,
            "venue": venue.id,
            "date": date,
            "startTime": start_time,
            "endTime": end_time,
            "price": price,
            "basePrice": venue.basePrice,
            "status": "available",
        })

    return slots
