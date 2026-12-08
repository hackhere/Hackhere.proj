"""Hotel search: filtering, availability and ranking (API contract section 4)."""

from dataclasses import dataclass, field

from app.core.errors import invalid_request
from app.features.hotel_details.repository import HotelRecord
from app.features.hotel_details.service import CatalogueService, Stay
from app.features.hotel_search.schemas import SortOrder
from app.schemas.common import Amenity, Hotel

MAX_RESULTS = 100

# "Recommended" pulls each rating towards PRIOR_RATING as if it had PRIOR_REVIEWS
# extra reviews, so a 4.8 from 2,000 guests ranks above a 5.0 from three.
PRIOR_RATING = 4.0
PRIOR_REVIEWS = 50


@dataclass(frozen=True)
class SearchFilters:
    destination: str | None = None
    max_price: int | None = None
    min_rating: float | None = None
    amenities: frozenset[Amenity] = field(default_factory=frozenset)
    sort: SortOrder = SortOrder.RECOMMENDED


def parse_amenities(raw: str | None) -> frozenset[Amenity]:
    """`"pool,beachAccess"` -> {POOL, BEACH_ACCESS}. An unknown value is an error,
    since no hotel could match it."""
    if not raw:
        return frozenset()
    values = [value.strip() for value in raw.split(",") if value.strip()]
    known = {amenity.value: amenity for amenity in Amenity}
    unknown = [value for value in values if value not in known]
    if unknown:
        raise invalid_request(f"Unknown amenity: {', '.join(unknown)}.", field="amenities")
    return frozenset(known[value] for value in values)


def _matches_destination(hotel: HotelRecord, destination: str | None) -> bool:
    text = (destination or "").strip().casefold()
    if not text:
        return True
    return any(text in value.casefold() for value in (hotel.city, hotel.area, hotel.name))


def recommended_score(hotel: Hotel) -> float:
    return (hotel.rating * hotel.review_count + PRIOR_RATING * PRIOR_REVIEWS) / (
        hotel.review_count + PRIOR_REVIEWS
    )


def _sort(hotels: list[Hotel], order: SortOrder) -> list[Hotel]:
    # Every order ends with the hotel ID, so results never swap places between calls.
    match order:
        case SortOrder.PRICE_LOW:
            return sorted(hotels, key=lambda h: (h.price_per_night, h.id))
        case SortOrder.PRICE_HIGH:
            return sorted(hotels, key=lambda h: (-h.price_per_night, h.id))
        case SortOrder.RATING:
            return sorted(hotels, key=lambda h: (-h.rating, -h.review_count, h.id))
        case SortOrder.RECOMMENDED:
            return sorted(hotels, key=lambda h: (-recommended_score(h), h.id))


def search(catalogue: CatalogueService, stay: Stay | None, filters: SearchFilters) -> list[Hotel]:
    """Hotels matching the filters. With a stay, only hotels free for all of it, at the
    stay's price; without one (chat has no dates), every hotel at its usual price."""
    results: list[Hotel] = []
    for hotel in catalogue.published_hotels():
        if not _matches_destination(hotel, filters.destination):
            continue
        if filters.min_rating is not None and hotel.rating < filters.min_rating:
            continue
        if not filters.amenities <= set(hotel.amenities):
            continue
        if stay is None:
            price: int | None = catalogue.usual_hotel_price(hotel)
        else:
            price = catalogue.stay_price(hotel, stay)
        if price is None:
            continue
        if filters.max_price is not None and price > filters.max_price:
            continue
        results.append(catalogue.to_hotel(hotel, price))
    return _sort(results, filters.sort)[:MAX_RESULTS]
