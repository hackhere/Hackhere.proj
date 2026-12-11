"""Hotel search request and response (API contract section 4)."""

from enum import StrEnum

from app.schemas.common import ApiModel, Hotel


class SortOrder(StrEnum):
    RECOMMENDED = "recommended"
    PRICE_LOW = "priceLow"
    PRICE_HIGH = "priceHigh"
    RATING = "rating"


class Nearby(ApiModel):
    """The closest of the places the guest asked to be near (contract section 6.7)."""

    name: str
    distance_km: float


class SearchHotel(Hotel):
    """A hotel card with, when the search had `near`, how far it is from that place."""

    nearby: Nearby | None = None


class SearchResponse(ApiModel):
    hotels: list[SearchHotel]
    # What `near` was understood as, such as "Vagator Beach" or "the airport";
    # null when the search had no `near`, or nothing in it was recognised.
    near: str | None = None
