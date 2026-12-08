"""Offer rules: which offers are live, and what a code takes off a stay.

The app never sends a discount: quotes work it out here, and booking freezes it.
"""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.core.errors import ApiError
from app.features.hotel_details.repository import HotelRecord, PhotoRecord
from app.features.hotel_details.service import CatalogueService, paise_to_rupees
from app.features.offers.repository import OfferRecord
from app.features.offers.schemas import Offer

CODE = re.compile(r"^[A-Z0-9]{3,20}$")


class OfferNotApplicable(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def normalise_code(code: str) -> str:
    return code.strip().upper()


def is_live(offer: OfferRecord, today: date) -> bool:
    used_up = offer.total_limit is not None and offer.used >= offer.total_limit
    return offer.active and offer.starts_on <= today <= offer.ends_on and not used_up


def to_card(offer: OfferRecord, catalogue: CatalogueService) -> Offer:
    return Offer(
        code=offer.code,
        benefit=offer.benefit,
        title=offer.title,
        terms=offer.terms,
        image_url=catalogue.image_url(PhotoRecord(offer.image)),
    )


def live_cards(offers: list[OfferRecord], today: date, catalogue: CatalogueService) -> list[Offer]:
    """Live offers, ending soonest first."""
    live = sorted((o for o in offers if is_live(o, today)), key=lambda o: (o.ends_on, o.code))
    return [to_card(o, catalogue) for o in live]


def discount_paise(
    offer: OfferRecord | None,
    *,
    hotel: HotelRecord,
    subtotal_paise: int,
    today: date,
    user_uses: int,
) -> int:
    """The discount this offer gives on this stay; raises OfferNotApplicable with a
    reason the app can show."""
    if offer is None or not offer.active:
        raise OfferNotApplicable("This code isn't valid.")
    if today < offer.starts_on:
        raise OfferNotApplicable("This offer hasn't started yet.")
    if today > offer.ends_on:
        raise OfferNotApplicable("This offer has ended.")
    if offer.total_limit is not None and offer.used >= offer.total_limit:
        raise OfferNotApplicable("This offer has been fully used.")
    if offer.per_user_limit is not None and user_uses >= offer.per_user_limit:
        raise OfferNotApplicable("You've already used this offer.")
    if offer.cities and hotel.city not in offer.cities:
        raise OfferNotApplicable("This offer doesn't apply to this hotel.")
    if offer.hotel_ids and hotel.id not in offer.hotel_ids:
        raise OfferNotApplicable("This offer doesn't apply to this hotel.")
    if subtotal_paise < offer.min_spend_paise:
        minimum = f"{paise_to_rupees(offer.min_spend_paise):,}"
        raise OfferNotApplicable(f"This offer needs a stay of at least ₹{minimum}.")

    if offer.percent_off is not None:
        amount = int(
            (Decimal(subtotal_paise) * offer.percent_off / 100).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
        )
    else:
        amount = offer.amount_off_paise or 0
    if offer.max_discount_paise is not None:
        amount = min(amount, offer.max_discount_paise)
    return min(amount, subtotal_paise)


def offer_error(reason: str) -> ApiError:
    return ApiError(400, "offer_not_applicable", reason, field="offerCode")
