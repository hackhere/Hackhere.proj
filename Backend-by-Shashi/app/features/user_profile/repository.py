"""Saved hotels (the wishlist), per user.

Kept in memory until the database module (M5) replaces `MemoryWishlist` with a stored
version behind the same interface.
"""

from typing import Protocol


class WishlistStore(Protocol):
    async def saved(self, uid: str) -> list[str]:
        """Hotel IDs, most recently saved first."""
        ...

    async def save(self, uid: str, hotel_id: str) -> None:
        """Saving a hotel already saved changes nothing."""
        ...

    async def remove(self, uid: str, hotel_id: str) -> None: ...

    async def has(self, uid: str, hotel_id: str) -> bool: ...

    async def forget_user(self, uid: str) -> None: ...


class MemoryWishlist:
    def __init__(self) -> None:
        # uid -> hotel IDs in the order saved (dicts keep insertion order).
        self._saved: dict[str, dict[str, None]] = {}

    async def saved(self, uid: str) -> list[str]:
        return list(reversed(self._saved.get(uid, {})))

    async def save(self, uid: str, hotel_id: str) -> None:
        self._saved.setdefault(uid, {}).setdefault(hotel_id, None)

    async def remove(self, uid: str, hotel_id: str) -> None:
        self._saved.get(uid, {}).pop(hotel_id, None)

    async def has(self, uid: str, hotel_id: str) -> bool:
        return hotel_id in self._saved.get(uid, {})

    async def forget_user(self, uid: str) -> None:
        self._saved.pop(uid, None)
