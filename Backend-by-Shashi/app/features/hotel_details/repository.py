"""Hotel catalogue records: hotels, room types, nightly prices and rooms free per night.

`CatalogueRepository` is what the services read. `InMemoryCatalogue` is a snapshot of
the stored catalogue (`catalogue_store.py` reads it from the document store), or of
the demo file in tests.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Protocol

from pydantic import TypeAdapter

from app.schemas.common import Amenity

DEMO_CATALOGUE_FILE = Path(__file__).resolve().parents[2] / "demo" / "catalogue.json"

FRIDAY, SATURDAY = 4, 5


@dataclass(frozen=True)
class PhotoRecord:
    # A path under /media (such as "demo/htl_x-1.png") or an absolute URL.
    image: str
    caption: str | None = None


@dataclass(frozen=True)
class RoomUnit:
    """One room as numbered on its door. Floor 1 is the first floor above the lobby."""

    number: str
    floor: int


@dataclass(frozen=True)
class RoomType:
    id: str
    name: str
    max_guests: int
    beds: str
    total_rooms: int
    base_price_paise: int
    refundable: bool
    description: str | None = None
    # Friday and Saturday nights, when different from the base price.
    weekend_price_paise: int | None = None
    # Refundable rooms: free cancellation until this many hours before check-in, then
    # `late_cancellation_nights` nights are charged. Non-refundable rooms never refund.
    free_cancellation_hours: int = 24
    late_cancellation_nights: int = 1
    photos: tuple[PhotoRecord, ...] = ()
    # Its rooms, when the hotel has numbered them; guests can then pick one. Empty for
    # rooms not on floors (cottages, villas) and hotels that assign rooms themselves.
    units: tuple[RoomUnit, ...] = ()
    # Rooms taken on a night: booked, plus held for a booking awaiting payment.
    booked: Mapping[date, int] = field(default_factory=dict)
    # Nights with no rooms for sale.
    closed: frozenset[date] = frozenset()
    # Nights the hotel set differently from normal: rooms for sale, price per room.
    rooms_on: Mapping[date, int] = field(default_factory=dict)
    price_on: Mapping[date, int] = field(default_factory=dict)


@dataclass(frozen=True)
class HotelRecord:
    id: str
    name: str
    area: str
    city: str
    rating: float
    review_count: int
    amenities: tuple[Amenity, ...]
    address: str
    latitude: float
    longitude: float
    description: str
    photos: tuple[PhotoRecord, ...]
    check_in_time: str
    check_out_time: str
    rooms: tuple[RoomType, ...]
    policies: tuple[str, ...] = ()
    published: bool = True
    # The supplier organisation that manages it; None for hotels the platform loaded.
    org_id: str | None = None
    # Hidden while its supplier is suspended (M13), without losing `published`.
    suspended: bool = False
    # Approved tours (M11): a 360° photo, a 3D model.
    has_360: bool = False
    has_3d: bool = False
    # Floors with rooms, not counting the lobby; None when rooms aren't numbered.
    floors: int | None = None

    @property
    def listed(self) -> bool:
        return self.published and not self.suspended


class CatalogueRepository(Protocol):
    def list_hotels(self) -> Sequence[HotelRecord]:
        """Listed hotels only: published and not suspended."""
        ...

    def get_hotel(self, hotel_id: str) -> HotelRecord | None:
        """A listed hotel, or None."""
        ...

    def rooms_free(self, room: RoomType, night: date) -> int | None:
        """Rooms still for sale that night; None when none are set up for it."""
        ...

    def nightly_price_paise(self, room: RoomType, night: date) -> int | None:
        """Price of one room that night; None when no price is set."""
        ...


class InMemoryCatalogue:
    def __init__(self, hotels: Sequence[HotelRecord]) -> None:
        self._hotels = [hotel for hotel in hotels if hotel.listed]
        self._by_id = {hotel.id: hotel for hotel in self._hotels}

    def list_hotels(self) -> Sequence[HotelRecord]:
        return self._hotels

    def get_hotel(self, hotel_id: str) -> HotelRecord | None:
        return self._by_id.get(hotel_id)

    def rooms_free(self, room: RoomType, night: date) -> int | None:
        if night in room.closed:
            return None
        total = room.rooms_on.get(night, room.total_rooms)
        return max(total - room.booked.get(night, 0), 0)

    def nightly_price_paise(self, room: RoomType, night: date) -> int | None:
        if night in room.price_on:
            return room.price_on[night]
        if room.weekend_price_paise is not None and night.weekday() in (FRIDAY, SATURDAY):
            return room.weekend_price_paise
        return room.base_price_paise


_HOTELS = TypeAdapter(list[HotelRecord])


def load_catalogue(path: Path = DEMO_CATALOGUE_FILE) -> InMemoryCatalogue:
    """Reads and checks a catalogue file in the shape of `app/demo/catalogue.json`."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return InMemoryCatalogue(_HOTELS.validate_python(data["hotels"]))
