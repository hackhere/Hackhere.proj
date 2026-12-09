"""The hotel catalogue in the document store (Firestore, or memory).

Layout:

- `hotels/{hotelId}`: the hotel, without its rooms
- `hotels/{hotelId}/rooms/{roomId}`: a room type, with `position` for its order
- `hotels/{hotelId}/rooms/{roomId}/nights/{YYYY-MM-DD}`: only nights that differ from
  normal: `{hotelId, roomId, date, booked, held, closed, rooms, pricePaise}`. A missing
  night has every room free at the usual price. `booked` and `held` change only inside
  booking transactions; `closed`, `rooms` and `pricePaise` are the hotel's calendar.

Search and details read a copy held in memory (`CatalogueCache`), refreshed every
minute and after every change this server makes, so browsing costs a few reads a
minute. Booking never trusts the copy: it checks the nights inside a transaction.
"""

import asyncio
import logging
import time
import weakref
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import replace
from datetime import date
from typing import Any

from pydantic import TypeAdapter

from app.core.documents import Data, Doc, Documents
from app.features.hotel_details.repository import (
    CatalogueRepository,
    HotelRecord,
    InMemoryCatalogue,
    RoomType,
)

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 60.0

_HOTEL = TypeAdapter(HotelRecord)
_ROOM = TypeAdapter(RoomType)
# Per-night fields kept in `nights` documents, not in the room document.
_NIGHT_FIELDS = {"booked", "closed", "rooms_on", "price_on"}


def hotel_path(hotel_id: str) -> str:
    return f"hotels/{hotel_id}"


def room_path(hotel_id: str, room_id: str) -> str:
    return f"hotels/{hotel_id}/rooms/{room_id}"


def night_path(hotel_id: str, room_id: str, night: date) -> str:
    return f"hotels/{hotel_id}/rooms/{room_id}/nights/{night.isoformat()}"


def empty_night(hotel_id: str, room_id: str, night: date) -> Data:
    return {
        "hotelId": hotel_id,
        "roomId": room_id,
        "date": night.isoformat(),
        "booked": 0,
        "held": 0,
        "closed": False,
        "rooms": None,
        "pricePaise": None,
    }


def units_taken(nights: list[Data]) -> set[str]:
    """Rooms picked by number (a night's `units`) on any of these nights."""
    return {str(unit) for night in nights for unit in night.get("units") or ()}


def hotel_doc(hotel: HotelRecord) -> Data:
    doc: Data = _HOTEL.dump_python(hotel, mode="json", exclude={"rooms"})
    return doc


def room_doc(room: RoomType, position: int) -> Data:
    doc: Data = _ROOM.dump_python(room, mode="json", exclude=_NIGHT_FIELDS)
    return {**doc, "position": position}


def hotel_documents(hotel: HotelRecord) -> list[tuple[str, Data]]:
    """A hotel as its documents: the hotel, its rooms and the nights that differ."""
    docs = [(hotel_path(hotel.id), hotel_doc(hotel))]
    for position, room in enumerate(hotel.rooms):
        docs.append((room_path(hotel.id, room.id), room_doc(room, position)))
        special = set(room.booked) | room.closed | set(room.rooms_on) | set(room.price_on)
        for night in sorted(special):
            data = empty_night(hotel.id, room.id, night)
            data |= {
                "booked": room.booked.get(night, 0),
                "closed": night in room.closed,
                "rooms": room.rooms_on.get(night),
                "pricePaise": room.price_on.get(night),
            }
            docs.append((night_path(hotel.id, room.id, night), data))
    return docs


def hotels_from_docs(
    hotels: Iterable[Data], rooms: Iterable[tuple[str, Data]], nights: Iterable[Data]
) -> list[HotelRecord]:
    """Hotels from their documents. `rooms` pairs each room document with its hotel ID."""
    taken: dict[tuple[str, str], dict[date, int]] = defaultdict(dict)
    closed: dict[tuple[str, str], set[date]] = defaultdict(set)
    rooms_on: dict[tuple[str, str], dict[date, int]] = defaultdict(dict)
    price_on: dict[tuple[str, str], dict[date, int]] = defaultdict(dict)
    for night in nights:
        key, day = (night["hotelId"], night["roomId"]), date.fromisoformat(night["date"])
        count = int(night.get("booked") or 0) + int(night.get("held") or 0)
        if count:
            taken[key][day] = count
        if night.get("closed"):
            closed[key].add(day)
        if night.get("rooms") is not None:
            rooms_on[key][day] = int(night["rooms"])
        if night.get("pricePaise") is not None:
            price_on[key][day] = int(night["pricePaise"])

    rooms_by_hotel: dict[str, list[tuple[int, RoomType]]] = defaultdict(list)
    for hotel_id, doc in rooms:
        fields = {k: v for k, v in doc.items() if k != "position"}
        room = _ROOM.validate_python(fields)
        key = (hotel_id, room.id)
        room = replace(
            room,
            booked=taken[key],
            closed=frozenset(closed[key]),
            rooms_on=rooms_on[key],
            price_on=price_on[key],
        )
        rooms_by_hotel[hotel_id].append((int(doc.get("position", 0)), room))

    records = []
    for doc in hotels:
        ordered = sorted(rooms_by_hotel.get(doc["id"], []), key=lambda p: (p[0], p[1].id))
        if not ordered:
            logger.warning("hotel_without_rooms_skipped", extra={"hotel_id": doc["id"]})
            continue
        records.append(_HOTEL.validate_python({**doc, "rooms": [r for _, r in ordered]}))
    return records


def _room_pairs(docs: list[Doc]) -> list[tuple[str, Data]]:
    return [(doc.parent_id(), doc.data) for doc in docs]


async def read_catalogue(docs: Documents, today: date) -> InMemoryCatalogue:
    """Every hotel and room, and the nights from today on."""
    hotels = [doc.data for doc in await docs.query("hotels")]
    rooms = _room_pairs(await docs.query("rooms", group=True))
    upcoming = await docs.query("nights", group=True, where=[("date", ">=", today.isoformat())])
    return InMemoryCatalogue(hotels_from_docs(hotels, rooms, [n.data for n in upcoming]))


async def read_hotel(docs: Documents, hotel_id: str, today: date) -> HotelRecord | None:
    """One hotel straight from the store, listed or not (for suppliers and reviewers)."""
    hotel = await docs.get(hotel_path(hotel_id))
    if hotel is None:
        return None
    rooms = await docs.query(f"{hotel_path(hotel_id)}/rooms")
    nights: list[Data] = []
    for room in rooms:
        found = await docs.query(f"{room.path}/nights", where=[("date", ">=", today.isoformat())])
        nights.extend(n.data for n in found)
    records = hotels_from_docs([hotel], _room_pairs(rooms), nights)
    return records[0] if records else None


async def write_hotels(docs: Documents, hotels: Iterable[HotelRecord]) -> int:
    """Writes hotels with their rooms and nights; each document is overwritten whole,
    so running it again gives the same result. Returns the number of documents."""
    return await docs.write_many(item for hotel in hotels for item in hotel_documents(hotel))


class CatalogueCache:
    """The catalogue as last read, re-read when older than `refresh_seconds`, when the
    date changes, or after `invalidate()`.

    If a re-read fails, the last good copy keeps serving and the failure is logged.
    Only a failure with no copy at all reaches the caller.
    """

    def __init__(
        self,
        load: Callable[[date], Awaitable[CatalogueRepository]],
        refresh_seconds: float = REFRESH_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._load = load
        self._refresh_seconds = refresh_seconds
        self._clock = clock
        self._current: CatalogueRepository | None = None
        self._loaded_at = 0.0
        self._loaded_for: date | None = None
        self._stale = False
        self._lock = asyncio.Lock()

    def invalidate(self) -> None:
        self._stale = True

    def _fresh(self, today: date) -> bool:
        return (
            self._current is not None
            and not self._stale
            and self._loaded_for == today
            and self._clock() - self._loaded_at < self._refresh_seconds
        )

    async def get(self, today: date) -> CatalogueRepository:
        if not self._fresh(today):
            async with self._lock:
                if not self._fresh(today):  # another request may have refreshed it
                    self._stale = False
                    try:
                        self._current = await self._load(today)
                    except Exception:
                        if self._current is None:
                            raise
                        logger.exception("catalogue_refresh_failed: serving the last copy")
                    # After a failure, try again after another full interval.
                    self._loaded_at = self._clock()
                    self._loaded_for = today
        assert self._current is not None
        return self._current


_caches: "weakref.WeakKeyDictionary[Any, CatalogueCache]" = weakref.WeakKeyDictionary()


def catalogue_cache(docs: Documents) -> CatalogueCache:
    """The cache for this store (one per store, so tests with their own stores
    never share a copy)."""
    cache = _caches.get(docs)
    if cache is None:
        cache = CatalogueCache(lambda today: read_catalogue(docs, today))
        _caches[docs] = cache
    return cache


def catalogue_changed(docs: Documents) -> None:
    """Call after changing hotels, rooms or nights, so the next read sees it."""
    cache = _caches.get(docs)
    if cache is not None:
        cache.invalidate()
