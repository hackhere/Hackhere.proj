"""Chat replies without an AI model.

Used when no model is set up, and as the fallback when the model fails or is too slow.
It reads a city, a budget, a minimum rating, must-have amenities and a sort order from
the user's words, runs the same search as the search page, and lists up to three hotels.
It never pretends to understand more than that.
"""

import re
from dataclasses import dataclass, field

from app.features.ai_assistant.schemas import MAX_SUGGESTIONS, ChatMessage, ChatReply, ChatRole
from app.features.hotel_details.service import CatalogueService
from app.features.hotel_search.schemas import SortOrder
from app.features.hotel_search.service import SearchFilters, search
from app.schemas.common import Amenity

# Other names people use for a city.
CITY_ALIASES = {"bengaluru": "Bangalore", "madras": "Chennai", "kovai": "Coimbatore"}

AMENITY_WORDS: dict[Amenity, str] = {
    Amenity.WIFI: r"wi-?fi|internet",
    Amenity.POOL: r"pool|swim\w*",
    Amenity.BREAKFAST: r"breakfast",
    Amenity.SPA: r"spa|massage",
    Amenity.GYM: r"gym|fitness|workout",
    Amenity.PARKING: r"parking|car park",
    Amenity.BEACH_ACCESS: r"beach\w*|seaside|sea ?view|seafront|by the sea",
}

AMENITY_LABELS: dict[Amenity, str] = {
    Amenity.WIFI: "Wi-Fi",
    Amenity.POOL: "a pool",
    Amenity.BREAKFAST: "breakfast",
    Amenity.SPA: "a spa",
    Amenity.GYM: "a gym",
    Amenity.PARKING: "parking",
    Amenity.BEACH_ACCESS: "beach access",
}

SORT_WORDS: list[tuple[SortOrder, str]] = [
    (SortOrder.PRICE_LOW, r"cheap\w*|budget|affordable|lowest price|inexpensive"),
    (SortOrder.PRICE_HIGH, r"luxur\w*|premium|fancy|upscale"),
    (SortOrder.RATING, r"best|top[- ]rated|highest[- ]rated"),
]

_BUDGET = re.compile(
    r"(?:under|below|less than|within|max(?:imum)?|up ?to|cheaper than|budget(?: of| is)?)"
    r"\s*(?:₹|rs\.?|inr|rupees)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|thousand)?",
    re.IGNORECASE,
)
_RATING = re.compile(
    r"(?:rated|rating)\s*(?:of|above|over|at least)?\s*(\d(?:\.\d)?)"
    r"|(\d(?:\.\d)?)\s*(?:\+|or above|or more|and above)?\s*(?:rating|rated)",
    re.IGNORECASE,
)


@dataclass
class Wishes:
    destination: str | None = None
    max_price: int | None = None
    min_rating: float | None = None
    amenities: set[Amenity] = field(default_factory=set)
    sort: SortOrder = SortOrder.RECOMMENDED

    @property
    def empty(self) -> bool:
        return (
            self.destination is None
            and self.max_price is None
            and self.min_rating is None
            and not self.amenities
            and self.sort is SortOrder.RECOMMENDED
        )


def _has(words: str, text: str) -> bool:
    return re.search(rf"\b(?:{words})\b", text, re.IGNORECASE) is not None


def _places(catalogue: CatalogueService) -> dict[str, str]:
    """Every name a user might type for a place, lower-cased, to the search term for it."""
    places: dict[str, str] = {}
    for hotel in catalogue.published_hotels():
        places[hotel.city.casefold()] = hotel.city
        for part in hotel.area.split(","):
            if part.strip():
                places[part.strip().casefold()] = part.strip()
    for alias, city in CITY_ALIASES.items():
        if city.casefold() in places:
            places[alias] = city
    return places


def _destination(text: str, places: dict[str, str]) -> str | None:
    # Longest name first, so "Marina Beach" wins over a shorter name inside it.
    for name in sorted(places, key=len, reverse=True):
        if re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE):
            return places[name]
    return None


def _budget(text: str) -> int | None:
    match = _BUDGET.search(text)
    if not match:
        return None
    amount = float(match.group(1).replace(",", ""))
    if match.group(2):
        amount *= 1000
    return int(amount) if amount >= 1 else None


def _rating(text: str) -> float | None:
    match = _RATING.search(text)
    if not match:
        return None
    value = float(match.group(1) or match.group(2))
    return value if 0 < value <= 5 else None


def read_wishes(text: str, places: dict[str, str]) -> Wishes:
    wishes = Wishes(
        destination=_destination(text, places),
        max_price=_budget(text),
        min_rating=_rating(text),
        amenities={a for a, words in AMENITY_WORDS.items() if _has(words, text)},
    )
    for order, words in SORT_WORDS:
        if _has(words, text):
            wishes.sort = order
            break
    # "Beach" named as a place ("Marina Beach") isn't a request for beach access.
    if wishes.destination and "beach" in wishes.destination.casefold():
        wishes.amenities.discard(Amenity.BEACH_ACCESS)
    return wishes


def _earlier_wishes(
    messages: list[ChatMessage], places: dict[str, str], catalogue: CatalogueService
) -> Wishes:
    """What the conversation asked for before the last message, newest first: the
    must-haves from the latest user message that had any, and the place from the latest
    user message that named one, or else the city of the hotels shown most recently."""
    earlier = Wishes()
    shown_city: str | None = None
    for message in reversed(messages[:-1]):
        if message.role is ChatRole.USER:
            wishes = read_wishes(message.text, places)
            if not earlier.amenities:
                earlier.amenities = wishes.amenities
            if wishes.destination:
                earlier.destination = wishes.destination
                return earlier
        elif message.hotel_ids and shown_city is None:
            hotels = [catalogue.repository.get_hotel(i) for i in message.hotel_ids]
            cities = {h.city for h in hotels if h is not None}
            if len(cities) == 1:
                shown_city = cities.pop()
    earlier.destination = shown_city
    return earlier


def format_rupees(amount: int) -> str:
    """Indian digit grouping: 123456 -> "₹1,23,456"."""
    digits = str(amount)
    if len(digits) <= 3:
        return f"₹{digits}"
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    groups.insert(0, head)
    return f"₹{','.join(groups)},{tail}"


def _describe(wishes: Wishes) -> str:
    parts = [f"in {wishes.destination}" if wishes.destination else "across our cities"]
    if wishes.amenities:
        labels = [AMENITY_LABELS[a] for a in Amenity if a in wishes.amenities]
        joined = labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " and " + labels[-1]
        parts.append(f"with {joined}")
    if wishes.min_rating is not None:
        parts.append(f"rated {wishes.min_rating:g} or more")
    if wishes.max_price is not None:
        parts.append(f"under {format_rupees(wishes.max_price)} a night")
    return " ".join(parts)


def _help_text(catalogue: CatalogueService) -> str:
    cities = sorted({h.city for h in catalogue.published_hotels()}, key=str.casefold)
    listed = ", ".join(cities[:-1]) + " and " + cities[-1] if len(cities) > 1 else "".join(cities)
    return (
        f"I can suggest hotels in {listed}.\n"
        "Tell me a city, a budget per night or what you need, "
        'for example "Goa, beach access, under ₹5,000".'
    )


def plan_reply(messages: list[ChatMessage], catalogue: CatalogueService) -> ChatReply:
    places = _places(catalogue)
    wishes = read_wishes(messages[-1].text, places)
    if wishes.destination is None:
        earlier = _earlier_wishes(messages, places, catalogue)
        wishes.destination = earlier.destination
        if not wishes.amenities:
            wishes.amenities = earlier.amenities
    if wishes.empty:
        return ChatReply(text=_help_text(catalogue))

    filters = SearchFilters(
        destination=wishes.destination,
        max_price=wishes.max_price,
        min_rating=wishes.min_rating,
        amenities=frozenset(wishes.amenities),
        sort=wishes.sort,
    )
    found = search(catalogue, None, filters)
    if not found:
        return ChatReply(
            text=f"I couldn't find hotels {_describe(wishes)}. "
            "Try a higher budget or fewer must-haves."
        )

    shown = found[:MAX_SUGGESTIONS]
    count = "Here is a hotel" if len(shown) == 1 else f"Here are {len(shown)} hotels"
    if len(found) > len(shown):
        count = f"Here are the top {len(shown)} of {len(found)} hotels"
    lines = [f"{count} {_describe(wishes)}:"]
    lines += [
        f"{h.name}, {h.area}: {format_rupees(h.price_per_night)} a night, rated {h.rating:g}"
        for h in shown
    ]
    lines.append("These are usual prices. Pick dates on a hotel's page to see the exact price.")
    return ChatReply(
        text="\n".join(lines),
        hotels=[catalogue.to_suggestion(catalogue.get_hotel(h.id)) for h in shown],
    )
