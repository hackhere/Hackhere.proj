"""GET /hotels/search (API contract section 4)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import Catalogue, Today
from app.features.hotel_details.service import MAX_GUESTS, MAX_ROOMS, validate_stay
from app.features.hotel_search.schemas import SearchResponse, SortOrder
from app.features.hotel_search.service import SearchFilters, parse_amenities, search
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/hotels")


@router.get(
    "/search",
    response_model=SearchResponse,
    summary="Search hotels with rooms free for a stay",
    responses={400: {"model": ErrorResponse}},
)
def search_hotels(
    catalogue: Catalogue,
    today: Today,
    check_in: Annotated[date, Query(alias="checkIn", description="Today or later.")],
    check_out: Annotated[
        date, Query(alias="checkOut", description="After checkIn, at most 395 days from today.")
    ],
    rooms: Annotated[int, Query(ge=1, le=MAX_ROOMS)],
    guests: Annotated[int, Query(ge=1, le=MAX_GUESTS, description="At least one per room.")],
    destination: Annotated[
        str | None, Query(max_length=100, description="City, area or hotel name.")
    ] = None,
    max_price: Annotated[
        int | None, Query(alias="maxPrice", gt=0, description="Rupees per room per night.")
    ] = None,
    min_rating: Annotated[float | None, Query(alias="minRating", ge=0, le=5)] = None,
    amenities: Annotated[
        str | None, Query(description="Comma-separated; hotels must have all of them.")
    ] = None,
    sort: SortOrder = SortOrder.RECOMMENDED,
) -> SearchResponse:
    stay = validate_stay(check_in, check_out, rooms, guests, today)
    filters = SearchFilters(
        destination=destination,
        max_price=max_price,
        min_rating=min_rating,
        amenities=parse_amenities(amenities),
        sort=sort,
    )
    return SearchResponse(hotels=search(catalogue, stay, filters))
