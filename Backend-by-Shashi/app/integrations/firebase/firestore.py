"""Each user's wishlist and notifications in Firestore.

Layout:

- `users/{uid}/wishlist/{hotelId}`: `{savedAt}`
- `users/{uid}/notifications/{id}`: `{kind, title, body, createdAt, read}`

Bookings and everything newer use the shared document store (`documents.py`).

Only this API reads and writes them, with the service account. The security rules in
`firebase/firestore.rules` keep apps and browsers out entirely.
"""

import secrets
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from google.api_core.exceptions import AlreadyExists
from google.cloud.firestore import AsyncClient, FieldFilter, Query

from app.features.notifications.repository import NotificationRecord
from app.features.notifications.schemas import NotificationKind

BATCH_LIMIT = 400  # Firestore allows 500 writes per batch


def _now() -> datetime:
    return datetime.now(UTC)


class FirestoreWishlist:
    def __init__(self, db: AsyncClient, clock: Callable[[], datetime] = _now) -> None:
        self._db = db
        self._clock = clock

    def _saved(self, uid: str) -> Any:
        return self._db.collection("users").document(uid).collection("wishlist")

    async def saved(self, uid: str) -> list[str]:
        query = self._saved(uid).order_by("savedAt", direction=Query.DESCENDING)
        return [doc.id async for doc in query.stream()]

    async def save(self, uid: str, hotel_id: str) -> None:
        try:
            # create() fails if it exists, so saving again keeps the first time.
            await self._saved(uid).document(hotel_id).create({"savedAt": self._clock()})
        except AlreadyExists:
            pass

    async def remove(self, uid: str, hotel_id: str) -> None:
        await self._saved(uid).document(hotel_id).delete()

    async def has(self, uid: str, hotel_id: str) -> bool:
        return bool((await self._saved(uid).document(hotel_id).get()).exists)

    async def forget_user(self, uid: str) -> None:
        await self._db.recursive_delete(self._saved(uid))


def _notification(uid: str, doc_id: str, data: dict[str, Any]) -> NotificationRecord:
    return NotificationRecord(
        id=doc_id,
        uid=uid,
        kind=NotificationKind(data["kind"]),
        title=data["title"],
        body=data["body"],
        created_at=data["createdAt"],
        read=bool(data.get("read", False)),
    )


class FirestoreNotifications:
    def __init__(self, db: AsyncClient, clock: Callable[[], datetime] = _now) -> None:
        self._db = db
        self._clock = clock

    def _of(self, uid: str) -> Any:
        return self._db.collection("users").document(uid).collection("notifications")

    async def list_for(self, uid: str) -> list[NotificationRecord]:
        query = self._of(uid).order_by("createdAt", direction=Query.DESCENDING)
        return [_notification(uid, doc.id, doc.to_dict() or {}) async for doc in query.stream()]

    async def add(
        self, uid: str, kind: NotificationKind, title: str, body: str
    ) -> NotificationRecord:
        doc_id = f"ntf_{secrets.token_hex(6)}"
        data = {
            "kind": kind.value,
            "title": title,
            "body": body,
            "createdAt": self._clock(),
            "read": False,
        }
        await self._of(uid).document(doc_id).set(data)
        return _notification(uid, doc_id, data)

    async def mark_read(self, uid: str, notification_id: str) -> bool:
        ref = self._of(uid).document(notification_id)
        if not (await ref.get()).exists:
            return False
        await ref.update({"read": True})
        return True

    async def mark_all_read(self, uid: str) -> None:
        unread = self._of(uid).where(filter=FieldFilter("read", "==", False))
        batch, count = self._db.batch(), 0
        async for doc in unread.stream():
            batch.update(doc.reference, {"read": True})
            count += 1
            if count % BATCH_LIMIT == 0:
                await batch.commit()
                batch = self._db.batch()
        if count % BATCH_LIMIT:
            await batch.commit()

    async def forget_user(self, uid: str) -> None:
        await self._db.recursive_delete(self._of(uid))
