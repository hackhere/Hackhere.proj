"""Models shared by several features, matching the API contract's shared objects (section 7)."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Base for JSON the app sends or reads: camelCase on the wire, snake_case in Python."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )


class Amenity(StrEnum):
    """Contract section 7.2. The order here is the order the app shows them in."""

    WIFI = "wifi"
    POOL = "pool"
    BREAKFAST = "breakfast"
    SPA = "spa"
    GYM = "gym"
    PARKING = "parking"
    BEACH_ACCESS = "beachAccess"


AMENITY_ORDER: tuple[Amenity, ...] = tuple(Amenity)


class Location(ApiModel):
    latitude: float
    longitude: float


class Hotel(ApiModel):
    """Contract section 7.1: a hotel card in search results and the wishlist."""

    id: str
    name: str
    area: str
    city: str
    rating: float
    review_count: int
    price_per_night: int
    amenities: list[Amenity]
    image_url: str
    location: Location


class HotelSuggestion(ApiModel):
    """Contract section 7.4: the smaller hotel card under a chat reply."""

    id: str
    name: str
    area: str
    city: str
    rating: float
    price_per_night: int
    image_url: str


class ErrorDetail(ApiModel):
    """Contract section 8. `field` and `retry_after` are left out when they don't apply."""

    code: str
    message: str
    field: str | None = None
    retry_after: int | None = None


class ErrorResponse(ApiModel):
    error: ErrorDetail
