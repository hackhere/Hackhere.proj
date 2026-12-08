"""Notifications (API contract section 6a.3)."""

from fastapi import APIRouter, Response, status

from app.core.errors import not_found
from app.core.security import CurrentUser
from app.deps import Notifications
from app.features.notifications.schemas import Notification, NotificationsResponse

router = APIRouter(prefix="/notifications")


@router.get("", response_model=NotificationsResponse)
async def list_notifications(user: CurrentUser, store: Notifications) -> NotificationsResponse:
    """The logged-in user's notifications, newest first."""
    records = await store.list_for(user["uid"])
    return NotificationsResponse(
        notifications=[
            Notification(
                id=r.id,
                kind=r.kind,
                title=r.title,
                body=r.body,
                created_at=r.created_at,
                read=r.read,
            )
            for r in records
        ]
    )


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(user: CurrentUser, store: Notifications) -> Response:
    await store.mark_all_read(user["uid"])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(notification_id: str, user: CurrentUser, store: Notifications) -> Response:
    """Mark one as read. Another user's notification is 404, like one that doesn't exist."""
    if not await store.mark_read(user["uid"], notification_id):
        raise not_found("No such notification.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
