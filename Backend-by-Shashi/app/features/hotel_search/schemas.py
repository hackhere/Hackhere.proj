"""Hotel search request and response (API contract section 4)."""

from enum import StrEnum

from app.schemas.common import ApiModel, Hotel


class SortOrder(StrEnum):
    RECOMMENDED = "recommended"
    PRICE_LOW = "priceLow"
    PRICE_HIGH = "priceHigh"
    RATING = "rating"


class SearchResponse(ApiModel):
    hotels: list[Hotel]
