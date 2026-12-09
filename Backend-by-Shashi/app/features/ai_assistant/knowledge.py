"""What the assistants know besides the hotel listings: guest reviews, 360° and 3D
tours, live offers, and the price of a whole stay, worked out the way a quote is.

Everything here reads our own data, so the model can state it as fact. Amounts are
whole rupees, as everywhere in the API.
"""

from collections import defaultdict
from datetime import date
from typing import Any

from app.core.config import TaxSlab
from app.core.documents import Documents
from app.features.hotel_details.repository import HotelRecord
from app.features.hotel_details.service import CatalogueService, Stay, paise_to_rupees
from app.features.offers import repository as offers_store
from app.features.offers.repository import OfferRecord
from app.features.offers.service import (
    OfferNotApplicable,
    discount_paise,
    is_live,
    normalise_code,
)
from app.features.reviews.repository import reviews_for_hotel
from app.features.room_booking.service import taxes_paise
from app.features.tours.repository import TourStatus, tours_for_hotel

DETAIL_REVIEWS = 3
MAX_REVIEWS = 15


async def guest_reviews(docs: Documents, hotel_id: str, limit: int) -> list[dict[str, Any]]:
    """The newest written reviews guests can see, newest first."""
    shown = [r for r in await reviews_for_hotel(docs, hotel_id) if r.text and not r.hidden]
    return [
        {"rating": r.rating, "text": r.text, "stayedIn": r.stayed_in, "by": r.author_name}
        for r in shown[:limit]
    ]


async def tours(docs: Documents, hotel: HotelRecord) -> list[dict[str, Any]]:
    """The hotel's approved 360° photos and 3D rooms."""
    rooms = {room.id: room.name for room in hotel.rooms}
    found = []
    for tour in await tours_for_hotel(docs, hotel.id):
        if tour.status is not TourStatus.APPROVED:
            continue
        fact: dict[str, Any] = {
            "kind": "360° photo" if tour.kind == "panorama" else "3D room",
            "title": tour.title,
        }
        if tour.room_id in rooms:
            fact["room"] = rooms[tour.room_id]
        if tour.sample:
            fact["sample"] = "an example of the kind of room, not a picture of this hotel"
        found.append(fact)
    return found


async def live_offers(docs: Documents, today: date) -> list[OfferRecord]:
    live = [o for o in await offers_store.active_offers(docs) if is_live(o, today)]
    return sorted(live, key=lambda o: (o.ends_on, o.code))


def fits(offer: OfferRecord, hotel: HotelRecord) -> bool:
    return (not offer.cities or hotel.city in offer.cities) and (
        not offer.hotel_ids or hotel.id in offer.hotel_ids
    )


def offer_fact(offer: OfferRecord, hotel_names: dict[str, str] | None = None) -> dict[str, Any]:
    fact: dict[str, Any] = {
        "code": offer.code,
        "title": offer.title,
        "benefit": offer.benefit,
        "terms": offer.terms,
        "endsOn": offer.ends_on.isoformat(),
    }
    if offer.min_spend_paise:
        fact["minimumStay"] = paise_to_rupees(offer.min_spend_paise)
    if offer.per_user_limit is not None:
        fact["usesPerGuest"] = offer.per_user_limit
    if hotel_names is not None:
        if offer.cities:
            fact["cities"] = list(offer.cities)
        if offer.hotel_ids:
            fact["hotels"] = [hotel_names.get(h, h) for h in offer.hotel_ids if h in hotel_names]
    return fact


def destinations(catalogue: CatalogueService) -> str:
    """One line per city: how many hotels and their usual price range."""
    by_city: dict[str, list[int]] = defaultdict(list)
    for hotel in catalogue.published_hotels():
        by_city[hotel.city].append(catalogue.usual_hotel_price(hotel))
    lines = []
    for city in sorted(by_city, key=str.casefold):
        prices = by_city[city]
        count = f"{len(prices)} hotel{'s' if len(prices) != 1 else ''}"
        lines.append(f"{city}: {count}, from ₹{min(prices):,} to ₹{max(prices):,} a night")
    return "\n".join(lines)


async def price_stay(
    catalogue: CatalogueService,
    docs: Documents,
    *,
    hotel_id: str,
    room_id: str,
    stay: Stay,
    offer_code: str | None,
    today: date,
    tax_slabs: list[TaxSlab],
) -> dict[str, Any]:
    """The whole stay's price for one room type, like a quote but holding nothing.
    Raises ApiError (404) for a hotel or room that isn't listed."""
    details = catalogue.details(hotel_id, stay)
    room = next((r for r in details.rooms if r.id == room_id), None)
    if room is None:
        raise LookupError(f"{details.name} has no room type {room_id}.")
    hotel = catalogue.get_hotel(hotel_id)
    record = next(r for r in hotel.rooms if r.id == room_id)
    repo = catalogue.repository
    nightly = [repo.nightly_price_paise(record, night) for night in stay.nights]
    nightly_paise = [p if p is not None else record.base_price_paise for p in nightly]
    subtotal = sum(nightly_paise) * stay.rooms

    result: dict[str, Any] = {
        "hotel": details.name,
        "room": room.name,
        "checkIn": stay.check_in.isoformat(),
        "checkOut": stay.check_out.isoformat(),
        "rooms": stay.rooms,
        "guests": stay.guests,
        "availability": room.availability,
        "nights": [
            {"date": night.isoformat(), "pricePerRoom": paise_to_rupees(p)}
            for night, p in zip(stay.nights, nightly_paise, strict=True)
        ],
        "subtotal": paise_to_rupees(subtotal),
    }
    discount = 0
    if offer_code and offer_code.strip():
        code = normalise_code(offer_code)
        try:
            discount = discount_paise(
                await offers_store.get_offer(docs, code),
                hotel=hotel,
                subtotal_paise=subtotal,
                today=today,
                user_uses=0,
            )
            result["offer"] = {"code": code, "discount": paise_to_rupees(discount)}
        except OfferNotApplicable as exc:
            result["offer"] = {"code": code, "notApplied": exc.reason}
    taxes = taxes_paise(nightly_paise, stay.rooms, discount, subtotal, tax_slabs)
    result |= {
        "taxes": paise_to_rupees(taxes),
        "total": paise_to_rupees(subtotal - discount + taxes),
        "refundable": room.refundable,
        "cancellationPolicy": room.cancellation_policy,
        "note": "The exact price is confirmed on the hotel's page when booking.",
    }
    return result
