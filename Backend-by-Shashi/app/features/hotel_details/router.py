"""GET /hotels/{id}: the hotel details page (API contract v0.4 proposal, section 1)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.errors import invalid_request
from app.deps import Catalogue, Today
from app.features.hotel_details.schemas import HotelDetailsResponse
from app.features.hotel_details.service import MAX_GUESTS, MAX_ROOMS, Stay, validate_stay
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/hotels")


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
    check_in: Annotated[date | None, Query(alias="checkIn")] = None,
    check_out: Annotated[date | None, Query(alias="checkOut")] = None,
    rooms: Annotated[int | None, Query(ge=1, le=MAX_ROOMS)] = None,
    guests: Annotated[int | None, Query(ge=1, le=MAX_GUESTS)] = None,
) -> HotelDetailsResponse:
    """Send `checkIn`, `checkOut`, `rooms` and `guests` together for prices and
    availability for that stay, or none of them for usual prices."""
    stay_values = {"checkIn": check_in, "checkOut": check_out, "rooms": rooms, "guests": guests}
    stay: Stay | None = None
    if any(value is not None for value in stay_values.values()):
        missing = next((name for name, value in stay_values.items() if value is None), None)
        if missing is not None:
            raise invalid_request(
                "Send checkIn, checkOut, rooms and guests together, or none of them.",
                field=missing,
            )
        assert check_in and check_out and rooms and guests
        stay = validate_stay(check_in, check_out, rooms, guests, today)
    return HotelDetailsResponse(hotel=catalogue.details(hotel_id, stay))
