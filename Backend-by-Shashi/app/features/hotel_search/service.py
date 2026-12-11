"""Hotel search: filtering, availability and ranking (API contract section 4)."""

import math
import re
from dataclasses import dataclass, field

from app.core.errors import invalid_request
from app.features.hotel_details.repository import HotelRecord
from app.features.hotel_details.service import CatalogueService, Stay
from app.features.hotel_search.landmarks import KIND_LABELS, KIND_WORDS, LANDMARKS, Landmark
from app.features.hotel_search.schemas import Nearby, SearchHotel, SortOrder
from app.schemas.common import Amenity, Hotel

MAX_RESULTS = 100

# "Recommended" pulls each rating towards PRIOR_RATING as if it had PRIOR_REVIEWS
# extra reviews, so a 4.8 from 2,000 guests ranks above a 5.0 from three.
PRIOR_RATING = 4.0
PRIOR_REVIEWS = 50

# A hotel farther than this from every place asked for is not "near" any of them.
NEAR_RADIUS_KM = 25.0
EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class SearchFilters:
    destination: str | None = None
    max_price: int | None = None
    min_rating: float | None = None
    amenities: frozenset[Amenity] = field(default_factory=frozenset)
    sort: SortOrder = SortOrder.RECOMMENDED
    near: str | None = None


@dataclass(frozen=True)
class NearPlaces:
    label: str
    landmarks: tuple[Landmark, ...]


def _words(text: str) -> str:
    """Lower case, punctuation as spaces, padded so `" beach "` matches whole words."""
    return f" {' '.join(re.sub(r'[^0-9a-z]+', ' ', text.casefold()).split())} "


def match_near(text: str | None) -> NearPlaces | None:
    """The landmarks a preferred location means. A named place wins over a kind of
    place, so "Calangute beach" is Calangute Beach, not every beach."""
    words = _words(text or "")
    if not words.strip():
        return None
    named = tuple(
        landmark
        for landmark in LANDMARKS
        if any(_words(name) in words for name in (landmark.name, *landmark.aliases))
    )
    if named:
        names = {landmark.name for landmark in named}
        label = named[0].name if len(names) == 1 else KIND_LABELS[named[0].kind]
        return NearPlaces(label, named)
    for kind, kind_words in KIND_WORDS.items():
        if any(f" {word} " in words for word in kind_words):
            return NearPlaces(
                KIND_LABELS[kind], tuple(item for item in LANDMARKS if item.kind == kind)
            )
    return None


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line (great-circle) distance."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def nearest(hotel: Hotel, places: NearPlaces) -> Nearby | None:
    here = hotel.location
    found = min(
        (
            (distance_km(here.latitude, here.longitude, item.latitude, item.longitude), item)
            for item in places.landmarks
        ),
        key=lambda pair: pair[0],
    )
    if found[0] > NEAR_RADIUS_KM:
        return None
    return Nearby(name=found[1].name, distance_km=round(found[0], 1))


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


def _sort(hotels: list[SearchHotel], order: SortOrder, near: bool) -> list[SearchHotel]:
    # Every order ends with the hotel ID, so results never swap places between calls.
    match order:
        case SortOrder.PRICE_LOW:
            return sorted(hotels, key=lambda h: (h.price_per_night, h.id))
        case SortOrder.PRICE_HIGH:
            return sorted(hotels, key=lambda h: (-h.price_per_night, h.id))
        case SortOrder.RATING:
            return sorted(hotels, key=lambda h: (-h.rating, -h.review_count, h.id))
        case SortOrder.RECOMMENDED if near:
            # Closest first; hotels not near any of the places come after, as usual.
            return sorted(
                hotels,
                key=lambda h: (
                    h.nearby is None,
                    h.nearby.distance_km if h.nearby else 0,
                    -recommended_score(h),
                    h.id,
                ),
            )
        case SortOrder.RECOMMENDED:
            return sorted(hotels, key=lambda h: (-recommended_score(h), h.id))


def search(
    catalogue: CatalogueService, stay: Stay | None, filters: SearchFilters
) -> list[SearchHotel]:
    """Hotels matching the filters. With a stay, only hotels free for all of it, at the
    stay's price; without one (chat has no dates), every hotel at its usual price.
    `near` never hides a hotel: it only says how far each is, and orders by it."""
    places = match_near(filters.near)
    results: list[SearchHotel] = []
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
        card = catalogue.to_hotel(hotel, price)
        nearby = nearest(card, places) if places else None
        results.append(SearchHotel(**dict(card), nearby=nearby))
    return _sort(results, filters.sort, near=places is not None)[:MAX_RESULTS]
