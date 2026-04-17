"""Export routes — PDF receipt and CSV bulk upload.

Intentional bugs:
* BE-22 — the PDF receipt is generated as a plain-text attachment (no real
  PDF library used) AND the QR data is the literal string "test" rather than
  the booking URL. Students are expected to swap in a proper PDF generator
  (e.g. reportlab) and a useful QR payload.
* BE-22 / BE-19 — `bulk-upload` accepts a CSV but doesn't process it.
"""

from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import Response

from src.dependencies import get_current_user
from src.models import Booking, Court, User, Venue
from src.schemas import ApiResponse


router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("/receipt/{booking_id}")
async def receipt(
    booking_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    booking = await Booking.get(PydanticObjectId(booking_id))
    if booking is None:
        raise HTTPException(404, "Booking not found")

    venue = await Venue.get(booking.venue)
    court = await Court.get(booking.court)

    # BUG: BE-22 — this is not a real PDF; it's a plain text blob with a
    # PDF content-type. QR "test" is also pointless.
    qr_data = "test"
    body = (
        "CourtSync\n"
        "Booking Receipt\n\n"
        f"Booking ID: {booking.id}\n"
        f"Date: {booking.bookingDate}\n"
        f"Time: {booking.startTime} - {booking.endTime}\n"
        f"Venue: {venue.name if venue else 'N/A'}\n"
        f"Court: {court.name if court else 'N/A'}\n"
        f"Amount: INR {booking.totalAmount}\n"
        f"Status: {booking.status}\n\n"
        f"QR: {qr_data}\n"
    )

    return Response(
        content=body.encode(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=receipt-{booking.id}.pdf"
        },
    )


@router.post("/bulk-upload", response_model=ApiResponse)
async def bulk_upload(
    user: Annotated[User, Depends(get_current_user)],
    file: UploadFile | None = File(None),
) -> ApiResponse:
    # BUG: BE-22 — no-op. Accepts the file, returns success, processes
    # nothing.
    return ApiResponse(
        success=True,
        message="Upload received",
        data={"processed": 0, "errors": []},
    )
