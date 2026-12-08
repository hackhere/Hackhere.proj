"""Notifications (API contract section 6a.3)."""

from enum import StrEnum

from pydantic import AwareDatetime, Field

from app.schemas.common import ApiModel


class NotificationKind(StrEnum):
    BOOKING = "booking"
    OFFER = "offer"
    ACCOUNT = "account"
    GENERAL = "general"


class Notification(ApiModel):
    id: str
    kind: NotificationKind
    title: str
    body: str = Field(max_length=300)
    # Always with a time zone, such as 2026-12-04T09:30:00Z.
    created_at: AwareDatetime
    read: bool


class NotificationsResponse(ApiModel):
    """Newest first."""

    notifications: list[Notification]
