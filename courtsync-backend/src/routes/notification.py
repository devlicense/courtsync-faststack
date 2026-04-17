from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import get_current_user
from src.models import Notification, User
from src.schemas import ApiResponse


router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=ApiResponse)
async def list_notifications(
    user: Annotated[User, Depends(get_current_user)],
    page: int = 1,
    limit: int = 20,
    unreadOnly: str | None = None,
) -> ApiResponse:
    filter_dict: dict = {"user": user.id}
    if unreadOnly == "true":
        filter_dict["isRead"] = False

    notifications = (
        await Notification.find(filter_dict)
        .sort([("createdAt", -1)])
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list()
    )
    total = await Notification.find(filter_dict).count()
    unread_count = await Notification.find(
        Notification.user == user.id, Notification.isRead == False  # noqa: E712
    ).count()

    return ApiResponse(
        success=True,
        data={
            "notifications": [_notif_dict(n) for n in notifications],
            "unreadCount": unread_count,
            "pagination": {"page": page, "limit": limit, "total": total},
        },
    )


@router.put("/read-all", response_model=ApiResponse)
async def mark_all_read(user: Annotated[User, Depends(get_current_user)]) -> ApiResponse:
    await Notification.find(
        Notification.user == user.id, Notification.isRead == False  # noqa: E712
    ).update({"$set": {"isRead": True}})
    return ApiResponse(success=True, message="All notifications marked as read")


@router.put("/{notification_id}/read", response_model=ApiResponse)
async def mark_read(
    notification_id: str,
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse:
    notif = await Notification.get(PydanticObjectId(notification_id))
    if notif is None or str(notif.user) != str(user.id):
        raise HTTPException(404, "Notification not found")
    notif.isRead = True
    await notif.save()
    return ApiResponse(success=True, data={"notification": _notif_dict(notif)})


def _notif_dict(n: Notification) -> dict:
    return {
        "_id": str(n.id),
        "user": str(n.user),
        "type": n.type,
        "title": n.title,
        "message": n.message,
        "isRead": n.isRead,
        "metadata": n.metadata,
        "createdAt": n.createdAt.isoformat() if n.createdAt else None,
    }
