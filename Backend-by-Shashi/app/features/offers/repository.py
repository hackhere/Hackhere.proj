"""Offers and coupon codes, in the document store.

- `offers/{CODE}`: the offer, with `used`: uses taken by bookings (held or paid)
- `offers/{CODE}/uses/{uid}`: `{count}` for one user

Uses are taken inside the booking transaction, so two bookings at once can't pass a
limit, and given back if the booking is never paid.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

from app.core.documents import Documents, dump, load


@dataclass(frozen=True)
class OfferRecord:
    code: str
    title: str
    benefit: str
    terms: str
    # A path under /media (such as "demo/offer_x.png") or an absolute URL.
    image: str
    starts_on: date
    ends_on: date
    # Exactly one of these two.
    percent_off: int | None = None
    amount_off_paise: int | None = None
    max_discount_paise: int | None = None
    min_spend_paise: int = 0
    # Empty means everywhere / every hotel.
    cities: tuple[str, ...] = ()
    hotel_ids: tuple[str, ...] = ()
    per_user_limit: int | None = 1
    total_limit: int | None = None
    active: bool = True
    # Who pays for the discount: a business record, not used in prices.
    funded_by: Literal["platform", "hotel"] = "platform"
    used: int = 0


def offer_path(code: str) -> str:
    return f"offers/{code}"


def use_path(code: str, uid: str) -> str:
    return f"offers/{code}/uses/{uid}"


async def get_offer(docs: Documents, code: str) -> OfferRecord | None:
    data = await docs.get(offer_path(code))
    return load(OfferRecord, data) if data is not None else None


async def uses_by(docs: Documents, code: str, uid: str) -> int:
    data = await docs.get(use_path(code, uid))
    return int(data["count"]) if data else 0


async def active_offers(docs: Documents) -> list[OfferRecord]:
    found = await docs.query("offers", where=[("active", "==", True)])
    return [load(OfferRecord, doc.data) for doc in found]


async def all_offers(docs: Documents) -> list[OfferRecord]:
    return [load(OfferRecord, doc.data) for doc in await docs.query("offers")]


async def save_offer(docs: Documents, offer: OfferRecord) -> None:
    """Writes the offer's terms, keeping its use count."""
    data = dump(offer)
    data.pop("used")
    await docs.merge(offer_path(offer.code), data)
