"""Hotel details response (API contract v0.4 proposal, section 1)."""

from enum import StrEnum
from typing import Annotated

from pydantic import Field

from app.schemas.common import ApiModel, Hotel


class Photo(ApiModel):
    image_url: str
    caption: str | None = None


class Location(ApiModel):
    latitude: float
    longitude: float


class Availability(StrEnum):
    AVAILABLE = "available"
    SOLD_OUT = "soldOut"
    TOO_SMALL = "tooSmall"


class Room(ApiModel):
    id: str
    name: str
    description: str | None = None
    max_guests: int
    beds: str
    photos: list[Photo]
    price_per_night: int
    # Only when the request gave dates, rooms and guests.
    availability: Availability | None = None
    refundable: bool
    cancellation_policy: str | None = None


class HotelDetails(Hotel):
    """The Hotel card fields, then the details page fields."""

    address: str
    location: Location
    description: str
    photos: list[Photo]
    check_in_time: str
    check_out_time: str
    policies: list[str]
    rooms: list[Room]
    # Whether GET /hotels/{id}/tours has a 360° photo or a 3D model.
    has360: bool = False
    has3d: Annotated[bool, Field(alias="has3d")] = False


class HotelDetailsResponse(ApiModel):
    hotel: HotelDetails


# The floor plan for picking a room (GET /hotels/{id}/rooms/{roomId}/layout)


class RoomUnitOut(ApiModel):
    # As on the door.
    number: str
    # False when the room type can't take the stay, or someone picked this room.
    available: bool


class RoomFloor(ApiModel):
    # 1 is the first floor above the lobby.
    number: int
    rooms: list[RoomUnitOut]


class RoomLayout(ApiModel):
    hotel_id: str
    hotel_name: str
    # The room type, priced as on the details page (for the stay, if one was sent).
    room: Room
    # Floors with rooms in the building, not counting the lobby.
    floor_count: int
    # Only floors with this room type, lowest first.
    floors: list[RoomFloor]


class RoomLayoutResponse(ApiModel):
    layout: RoomLayout
