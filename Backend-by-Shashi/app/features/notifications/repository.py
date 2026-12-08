"""Each user's notifications, newest first.

Notifications come only from real events: a welcome on sign-up now, booking and offer
news from later modules. Kept in memory until the database module (M5).
"""

import secrets
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Protocol

from app.features.notifications.schemas import NotificationKind


@dataclass(frozen=True)
class NotificationRecord:
    id: str
    uid: str
    kind: NotificationKind
    title: str
    body: str
    created_at: datetime
    read: bool = False


class NotificationStore(Protocol):
    async def list_for(self, uid: str) -> list[NotificationRecord]:
        """Newest first."""
        ...

    async def add(
        self, uid: str, kind: NotificationKind, title: str, body: str
    ) -> NotificationRecord: ...

    async def mark_read(self, uid: str, notification_id: str) -> bool:
        """False when the user has no such notification."""
        ...

    async def mark_all_read(self, uid: str) -> None: ...

    async def forget_user(self, uid: str) -> None: ...


class MemoryNotifications:
    def __init__(self, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._clock = clock
        self._by_user: dict[str, list[NotificationRecord]] = {}

    async def list_for(self, uid: str) -> list[NotificationRecord]:
        records = self._by_user.get(uid, [])
        # Newest first; for equal times, the one added later first.
        order = sorted(enumerate(records), key=lambda p: (p[1].created_at, p[0]), reverse=True)
        return [record for _, record in order]

    async def add(
        self, uid: str, kind: NotificationKind, title: str, body: str
    ) -> NotificationRecord:
        record = NotificationRecord(
            id=f"ntf_{secrets.token_hex(6)}",
            uid=uid,
            kind=kind,
            title=title,
            body=body,
            created_at=self._clock(),
        )
        self._by_user.setdefault(uid, []).append(record)
        return record

    async def mark_read(self, uid: str, notification_id: str) -> bool:
        records = self._by_user.get(uid, [])
        for i, record in enumerate(records):
            if record.id == notification_id:
                records[i] = replace(record, read=True)
                return True
        return False

    async def mark_all_read(self, uid: str) -> None:
        self._by_user[uid] = [replace(r, read=True) for r in self._by_user.get(uid, [])]

    async def forget_user(self, uid: str) -> None:
        self._by_user.pop(uid, None)
