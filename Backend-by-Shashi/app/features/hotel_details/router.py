"""GET /hotels/{id}: the hotel details page (API contract v0.4 proposal, section 1), and
the floor plan for picking a room."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.errors import invalid_request
from app.deps import Catalogue, Store, Today
from app.features.hotel_details.catalogue_store import night_path, units_taken
from app.features.hotel_details.schemas import HotelDetailsResponse, RoomLayoutResponse
from app.features.hotel_details.service import MAX_GUESTS, MAX_ROOMS, Stay, validate_stay
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/hotels")


CheckIn = Annotated[date | None, Query(alias="checkIn")]
CheckOut = Annotated[date | None, Query(alias="checkOut")]
Rooms = Annotated[int | None, Query(ge=1, le=MAX_ROOMS)]
Guests = Annotated[int | None, Query(ge=1, le=MAX_GUESTS)]


def optional_stay(
    check_in: date | None,
    check_out: date | None,
    rooms: int | None,
    guests: int | None,
    today: date,
) -> Stay | None:
    """All four together, or none of them."""
    values = {"checkIn": check_in, "checkOut": check_out, "rooms": rooms, "guests": guests}
    if all(value is None for value in values.values()):
        return None
    missing = next((name for name, value in values.items() if value is None), None)
    if missing is not None:
        raise invalid_request(
            "Send checkIn, checkOut, rooms and guests together, or none of them.",
            field=missing,
        )
    assert check_in and check_out and rooms and guests
    return validate_stay(check_in, check_out, rooms, guests, today)


@router.get(
    "/{hotel_id}",
    response_model=HotelDetailsResponse,
    response_model_exclude_none=True,
    summary="Get one hotel with its rooms",
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def get_hotel_details(
    hotel_id: str,
    catalogue: Catalogue,
    today: Today,
    check_in: CheckIn = None,
    check_out: CheckOut = None,
    rooms: Rooms = None,
    guests: Guests = None,
) -> HotelDetailsResponse:
    """Send `checkIn`, `checkOut`, `rooms` and `guests` together for prices and
    availability for that stay, or none of them for usual prices."""
    stay = optional_stay(check_in, check_out, rooms, guests, today)
    return HotelDetailsResponse(hotel=catalogue.details(hotel_id, stay))


@router.get(
    "/{hotel_id}/rooms/{room_id}/layout",
    response_model=RoomLayoutResponse,
    response_model_exclude_none=True,
    summary="Get the floor plan for picking a room",
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
async def get_room_layout(
    hotel_id: str,
    room_id: str,
    catalogue: Catalogue,
    docs: Store,
    today: Today,
    check_in: CheckIn = None,
    check_out: CheckOut = None,
    rooms: Rooms = None,
    guests: Guests = None,
) -> RoomLayoutResponse:
    """The floors and numbered rooms of one room type. Send the stay (all four, as for
    the hotel) to see which rooms are free for it; pick one with `roomNumber` on the
    quote. `404` when the hotel assigns these rooms itself."""
    stay = optional_stay(check_in, check_out, rooms, guests, today)
    taken: set[str] = set()
    if stay is not None:
        nights = await docs.get_many([night_path(hotel_id, room_id, n) for n in stay.nights])
        taken = units_taken([n for n in nights if n is not None])
    return RoomLayoutResponse(layout=catalogue.layout(hotel_id, room_id, stay, taken))
