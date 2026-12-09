"""Quotes and bookings in the document store, and the transactions that take rooms.

- `quotes/{id}`: a priced stay for one user, valid for a few minutes; holds nothing
- `bookings/{id}`: the booking, with `uid` naming its owner
- `bookingRefs/{reference}`: keeps references unique
- `idempotency/{hash}`: which booking an `Idempotency-Key` made

Rooms are counted on the catalogue's `nights` documents (`booked` and `held`, see
`hotel_details/catalogue_store.py`). Every change to those counts happens here, in a
transaction with the booking's own change, so each hold, confirmation and release
counts exactly once and no night is ever sold beyond its rooms. A room the guest
picked by number is listed in the night's `units` the same way, so no two bookings
get the same room on the same night.
"""

import hashlib
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Any

from app.core.documents import Data, Documents, Tx, dump, load
from app.features.hotel_details.catalogue_store import (
    empty_night,
    hotel_path,
    night_path,
    room_path,
    units_taken,
)
from app.features.offers.repository import offer_path, use_path
from app.features.room_booking.cancellation import Policy

SWITCHES_PATH = "settings/switches"


class BookingState(StrEnum):
    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    # Never paid: the hold ran out or the user gave up before paying.
    EXPIRED = "expired"


class RefundState(StrEnum):
    NONE = "none"
    PROCESSING = "processing"
    REFUNDED = "refunded"
    # The payment provider refused it; support has to act.
    FAILED = "failed"


@dataclass(frozen=True)
class Price:
    """Frozen when quoted. Paise throughout; the total is whole rupees."""

    nightly_paise: tuple[int, ...]  # one room, each night
    subtotal_paise: int  # every night, every room
    discount_paise: int
    taxes_paise: int
    total_paise: int
    offer_code: str | None = None


@dataclass(frozen=True)
class QuoteRecord:
    id: str
    uid: str
    hotel_id: str
    room_id: str
    check_in: date
    check_out: date
    rooms: int
    guests: int
    price: Price
    policy: Policy
    created_at: datetime
    expires_at: datetime
    booking_id: str | None = None
    # The room the guest picked on the floor plan; None lets the hotel assign it.
    room_number: str | None = None


@dataclass(frozen=True)
class Change:
    at: datetime
    state: BookingState
    note: str


@dataclass(frozen=True)
class BookingRecord:
    id: str
    reference: str
    uid: str
    hotel_id: str
    hotel_name: str
    hotel_area: str
    hotel_city: str
    # Picture path or URL, as in the catalogue.
    hotel_image: str
    room_id: str
    room_name: str
    check_in: date
    check_out: date
    check_in_time: str
    rooms: int
    guests: int
    price: Price
    policy: Policy
    state: BookingState
    created_at: datetime
    guest_name: str | None = None
    quote_id: str | None = None
    org_id: str | None = None
    # Rooms are held until then while the booking waits for payment.
    pay_by: datetime | None = None
    # Payment (M9)
    order_id: str | None = None
    payment_id: str | None = None
    paid_paise: int = 0
    paid_at: datetime | None = None
    refund_state: RefundState = RefundState.NONE
    refund_paise: int = 0  # asked for
    refunded_paise: int = 0  # money back so far
    refund_id: str | None = None
    cancelled_at: datetime | None = None
    history: tuple[Change, ...] = field(default=())
    # The room picked on the floor plan (one of `rooms`; the hotel assigns the rest).
    room_number: str | None = None

    @property
    def total_paise(self) -> int:
        return self.price.total_paise

    @property
    def nights(self) -> list[date]:
        count = (self.check_out - self.check_in).days
        return [self.check_in + timedelta(days=i) for i in range(count)]

    def moved(self, state: BookingState, at: datetime, note: str, **fields: Any) -> "BookingRecord":
        return replace(
            self, state=state, history=(*self.history, Change(at, state, note)), **fields
        )


def deleted_owner(uid: str) -> str:
    """Stands in for the owner of a deleted account's kept bookings: the same for all
    of one person's bookings, and not the account ID."""
    return "deleted_" + hashlib.sha256(uid.encode()).hexdigest()[:16]


def quote_path(quote_id: str) -> str:
    return f"quotes/{quote_id}"


def booking_path(booking_id: str) -> str:
    return f"bookings/{booking_id}"


def idempotency_path(uid: str, key: str) -> str:
    return "idempotency/" + hashlib.sha256(f"{uid}\n{key}".encode()).hexdigest()[:40]


# Errors the service turns into responses


class BookingError(Exception):
    pass


class QuoteMissing(BookingError):
    pass


class QuoteExpired(BookingError):
    pass


class QuoteUsed(BookingError):
    pass


class KeyReused(BookingError):
    """The Idempotency-Key was used for a different quote."""


class SoldOut(BookingError):
    pass


class RoomNumberTaken(BookingError):
    """The room picked by number was taken for one of the nights."""


class NotBookable(BookingError):
    """The hotel or room left the catalogue."""


class BookingsPaused(BookingError):
    pass


class OfferUsedUp(BookingError):
    pass


class ReferenceTaken(BookingError):
    pass


class WrongState(BookingError):
    pass


# Reading


async def get_quote(docs: Documents, quote_id: str) -> QuoteRecord | None:
    data = await docs.get(quote_path(quote_id))
    return load(QuoteRecord, data) if data else None


async def save_quote(docs: Documents, quote: QuoteRecord) -> None:
    await docs.set(quote_path(quote.id), dump(quote))


async def get_booking(docs: Documents, booking_id: str) -> BookingRecord | None:
    data = await docs.get(booking_path(booking_id))
    return load(BookingRecord, data) if data else None


async def save_booking(docs: Documents, booking: BookingRecord) -> None:
    """A plain write, outside the room counts: for tests and data fixes only."""
    await docs.set(booking_path(booking.id), dump(booking))


async def bookings_where(docs: Documents, field_name: str, value: object) -> list[BookingRecord]:
    found = await docs.query("bookings", where=[(field_name, "==", value)])
    return [load(BookingRecord, doc.data) for doc in found]


async def bookings_for_user(docs: Documents, uid: str) -> list[BookingRecord]:
    return await bookings_where(docs, "uid", uid)


async def bookings_in_state(docs: Documents, state: BookingState) -> list[BookingRecord]:
    return await bookings_where(docs, "state", state.value)


async def booking_for_order(docs: Documents, order_id: str) -> BookingRecord | None:
    found = await bookings_where(docs, "order_id", order_id)
    return found[0] if found else None


async def bookings_for_hotels(docs: Documents, hotel_ids: list[str]) -> list[BookingRecord]:
    found: list[BookingRecord] = []
    for start in range(0, len(hotel_ids), 30):  # Firestore's "in" takes up to 30 values
        chunk = hotel_ids[start : start + 30]
        docs_found = await docs.query("bookings", where=[("hotel_id", "in", chunk)])
        found.extend(load(BookingRecord, doc.data) for doc in docs_found)
    return found


async def all_bookings(docs: Documents) -> list[BookingRecord]:
    return [load(BookingRecord, doc.data) for doc in await docs.query("bookings")]


async def bookings_paused(docs: Documents) -> bool:
    switches = await docs.get(SWITCHES_PATH)
    return bool(switches and switches.get("bookings_paused"))


# Room counts inside a transaction


@dataclass
class _Nights:
    paths: list[str]
    data: list[Data]


async def _read_nights(tx: Tx, booking: BookingRecord) -> _Nights:
    paths = [night_path(booking.hotel_id, booking.room_id, n) for n in booking.nights]
    found = await tx.get_many(paths)
    data = [
        night if night is not None else empty_night(booking.hotel_id, booking.room_id, n)
        for night, n in zip(found, booking.nights, strict=True)
    ]
    return _Nights(paths, data)


def _all_free(nights: _Nights, room: Data, rooms: int) -> bool:
    for night in nights.data:
        total = night["rooms"] if night.get("rooms") is not None else room["total_rooms"]
        taken = int(night.get("booked") or 0) + int(night.get("held") or 0)
        if night.get("closed") or total - taken < rooms:
            return False
    return True


def _shift(
    tx: Tx,
    nights: _Nights,
    *,
    held: int = 0,
    booked: int = 0,
    take: str | None = None,
    give_back: str | None = None,
) -> None:
    """Changes each night's room counts, and takes or gives back a room by number."""
    for path, night in zip(nights.paths, nights.data, strict=True):
        units = [str(u) for u in night.get("units") or () if str(u) != give_back]
        if take is not None and take not in units:
            units.append(take)
        tx.set(
            path,
            night
            | {
                "held": max(int(night.get("held") or 0) + held, 0),
                "booked": max(int(night.get("booked") or 0) + booked, 0),
                "units": sorted(units),
            },
        )


async def _bookable_room(tx: Tx, hotel_id: str, room_id: str) -> Data:
    hotel = await tx.get(hotel_path(hotel_id))
    room = await tx.get(room_path(hotel_id, room_id))
    if hotel is None or room is None or not hotel.get("published") or hotel.get("suspended"):
        raise NotBookable()
    return room


# Transactions


async def create_booking(
    docs: Documents,
    *,
    quote_id: str,
    uid: str,
    key: str,
    booking_id: str,
    reference: str,
    guest_name: str | None,
    now: datetime,
    hold: timedelta,
) -> tuple[BookingRecord, bool]:
    """Takes the rooms and creates the booking awaiting payment. Returns the booking
    and whether it is new: the same key and quote again give the first booking back."""

    async def attempt(tx: Tx) -> tuple[BookingRecord, bool]:
        key_path = idempotency_path(uid, key)
        earlier = await tx.get(key_path)
        if earlier is not None:
            if earlier["quote_id"] != quote_id:
                raise KeyReused()
            found = await tx.get(booking_path(earlier["booking_id"]))
            assert found is not None
            return load(BookingRecord, found), False

        quote_data = await tx.get(quote_path(quote_id))
        if quote_data is None or quote_data["uid"] != uid:
            raise QuoteMissing()
        quote = load(QuoteRecord, quote_data)
        if quote.booking_id is not None:
            raise QuoteUsed()
        if quote.expires_at <= now:
            raise QuoteExpired()
        switches = await tx.get(SWITCHES_PATH)
        if switches and switches.get("bookings_paused"):
            raise BookingsPaused()
        if await tx.get(f"bookingRefs/{reference}") is not None:
            raise ReferenceTaken()
        hotel = await tx.get(hotel_path(quote.hotel_id))
        room = await _bookable_room(tx, quote.hotel_id, quote.room_id)
        assert hotel is not None

        booking = BookingRecord(
            id=booking_id,
            reference=reference,
            uid=uid,
            hotel_id=quote.hotel_id,
            hotel_name=hotel["name"],
            hotel_area=hotel["area"],
            hotel_city=hotel["city"],
            hotel_image=hotel["photos"][0]["image"],
            room_id=quote.room_id,
            room_name=room["name"],
            check_in=quote.check_in,
            check_out=quote.check_out,
            check_in_time=hotel["check_in_time"],
            rooms=quote.rooms,
            guests=quote.guests,
            price=quote.price,
            policy=quote.policy,
            state=BookingState.PENDING_PAYMENT,
            created_at=now,
            guest_name=guest_name,
            quote_id=quote.id,
            org_id=hotel.get("org_id"),
            pay_by=now + hold,
            history=(Change(now, BookingState.PENDING_PAYMENT, "Rooms held for payment."),),
            room_number=quote.room_number,
        )
        nights = await _read_nights(tx, booking)
        code = quote.price.offer_code
        offer = await tx.get(offer_path(code)) if code else None
        user_uses = await tx.get(use_path(code, uid)) if code else None

        if not _all_free(nights, room, booking.rooms):
            raise SoldOut()
        if booking.room_number is not None and booking.room_number in units_taken(nights.data):
            raise RoomNumberTaken()
        if code:
            if offer is None or not offer.get("active"):
                raise OfferUsedUp()
            used, count = int(offer.get("used") or 0), int((user_uses or {}).get("count") or 0)
            total_limit, per_user = offer.get("total_limit"), offer.get("per_user_limit")
            if (total_limit is not None and used >= total_limit) or (
                per_user is not None and count >= per_user
            ):
                raise OfferUsedUp()
            tx.merge(offer_path(code), {"used": used + 1})
            tx.set(use_path(code, uid), {"count": count + 1})

        _shift(tx, nights, held=booking.rooms, take=booking.room_number)
        tx.set(booking_path(booking.id), dump(booking))
        tx.set(f"bookingRefs/{reference}", {"booking_id": booking.id})
        tx.merge(quote_path(quote.id), {"booking_id": booking.id})
        tx.set(key_path, {"uid": uid, "quote_id": quote.id, "booking_id": booking.id})
        return booking, True

    return await docs.run(attempt)


class Settled(StrEnum):
    CONFIRMED = "confirmed"
    ALREADY = "already"  # this payment was already counted
    # Paid, but the hold had ended and the rooms are gone: refund everything.
    ROOM_GONE = "room_gone"
    # A second payment for a booking already paid: refund that payment.
    DUPLICATE = "duplicate"


async def settle_payment(
    docs: Documents, booking_id: str, *, payment_id: str, amount_paise: int, now: datetime
) -> tuple[BookingRecord, Settled]:
    """Records a captured payment and confirms the booking. A payment that arrives
    after the hold ended takes the rooms again if they're still free."""

    async def attempt(tx: Tx) -> tuple[BookingRecord, Settled]:
        data = await tx.get(booking_path(booking_id))
        assert data is not None
        booking = load(BookingRecord, data)
        if booking.payment_id == payment_id:
            return booking, Settled.ALREADY
        if booking.payment_id is not None or booking.state not in (
            BookingState.PENDING_PAYMENT,
            BookingState.EXPIRED,
        ):
            return booking, Settled.DUPLICATE

        paid = {"payment_id": payment_id, "paid_paise": amount_paise, "paid_at": now}
        nights = await _read_nights(tx, booking)
        if booking.state is BookingState.PENDING_PAYMENT:
            _shift(tx, nights, held=-booking.rooms, booked=booking.rooms)
            booking = booking.moved(BookingState.CONFIRMED, now, "Paid.", pay_by=None, **paid)
            result = Settled.CONFIRMED
        else:
            # The hold ended (expired): take the rooms again if nobody else has.
            room = await tx.get(room_path(booking.hotel_id, booking.room_id))
            code = booking.price.offer_code
            offer = await tx.get(offer_path(code)) if code else None
            user_uses = await tx.get(use_path(code, booking.uid)) if code else None
            if room is not None and _all_free(nights, room, booking.rooms):
                # The room picked by number may have gone meanwhile: the hotel then
                # assigns another of the same type.
                number = booking.room_number
                if number is not None and number in units_taken(nights.data):
                    number = None
                _shift(tx, nights, booked=booking.rooms, take=number)
                if code and offer is not None:  # honour the code it was quoted with
                    tx.merge(offer_path(code), {"used": int(offer.get("used") or 0) + 1})
                    count = int((user_uses or {}).get("count") or 0)
                    tx.set(use_path(code, booking.uid), {"count": count + 1})
                note = "Paid after the hold ended; rooms taken again."
                if number != booking.room_number:
                    note += f" Room {booking.room_number} was taken; the hotel assigns one."
                booking = booking.moved(
                    BookingState.CONFIRMED, now, note, pay_by=None, room_number=number, **paid
                )
                result = Settled.CONFIRMED
            else:
                booking = booking.moved(
                    BookingState.CANCELLED,
                    now,
                    "Paid after the rooms were taken; refunding.",
                    pay_by=None,
                    cancelled_at=now,
                    refund_state=RefundState.PROCESSING,
                    refund_paise=amount_paise,
                    **paid,
                )
                result = Settled.ROOM_GONE
        tx.set(booking_path(booking.id), dump(booking))
        return booking, result

    return await docs.run(attempt)


async def release_hold(
    docs: Documents, booking_id: str, *, now: datetime, note: str
) -> BookingRecord | None:
    """Ends an unpaid booking: frees its rooms and gives back its offer use. Returns
    None if it wasn't waiting for payment any more."""

    async def attempt(tx: Tx) -> BookingRecord | None:
        data = await tx.get(booking_path(booking_id))
        if data is None:
            return None
        booking = load(BookingRecord, data)
        if booking.state is not BookingState.PENDING_PAYMENT:
            return None
        nights = await _read_nights(tx, booking)
        code = booking.price.offer_code
        offer = await tx.get(offer_path(code)) if code else None
        user_uses = await tx.get(use_path(code, booking.uid)) if code else None

        _shift(tx, nights, held=-booking.rooms, give_back=booking.room_number)
        if code and offer is not None:
            tx.merge(offer_path(code), {"used": max(int(offer.get("used") or 0) - 1, 0)})
            count = int((user_uses or {}).get("count") or 0)
            tx.set(use_path(code, booking.uid), {"count": max(count - 1, 0)})
        booking = booking.moved(BookingState.EXPIRED, now, note, pay_by=None)
        tx.set(booking_path(booking.id), dump(booking))
        return booking

    return await docs.run(attempt)


async def cancel_paid(
    docs: Documents, booking_id: str, *, refund_paise: int, now: datetime, note: str
) -> BookingRecord:
    """Cancels a confirmed booking and frees its rooms; the refund is then sent by
    the payment module. The offer use stays counted."""

    async def attempt(tx: Tx) -> BookingRecord:
        data = await tx.get(booking_path(booking_id))
        assert data is not None
        booking = load(BookingRecord, data)
        if booking.state is not BookingState.CONFIRMED:
            raise WrongState()
        if refund_paise > booking.paid_paise - booking.refund_paise:
            raise ValueError("A refund can't exceed what was paid.")
        nights = await _read_nights(tx, booking)
        _shift(tx, nights, booked=-booking.rooms, give_back=booking.room_number)
        booking = booking.moved(
            BookingState.CANCELLED,
            now,
            note,
            cancelled_at=now,
            refund_paise=booking.refund_paise + refund_paise,
            refund_state=RefundState.PROCESSING if refund_paise else booking.refund_state,
        )
        tx.set(booking_path(booking.id), dump(booking))
        return booking

    return await docs.run(attempt)


async def attach_order(docs: Documents, booking_id: str, order_id: str) -> BookingRecord:
    """Links a payment order to the booking, unless one already is: then that one
    stays, so every payment for the booking goes to one order."""

    async def attempt(tx: Tx) -> BookingRecord:
        data = await tx.get(booking_path(booking_id))
        assert data is not None
        booking = load(BookingRecord, data)
        if booking.order_id is None:
            booking = replace(booking, order_id=order_id)
            tx.set(booking_path(booking.id), dump(booking))
        return booking

    return await docs.run(attempt)


async def update_booking(docs: Documents, booking_id: str, **fields: object) -> BookingRecord:
    """Changes payment details that don't touch rooms (order, refund progress)."""

    async def attempt(tx: Tx) -> BookingRecord:
        data = await tx.get(booking_path(booking_id))
        assert data is not None
        booking = replace(load(BookingRecord, data), **fields)  # type: ignore[arg-type]
        if booking.refunded_paise > booking.paid_paise:
            raise ValueError("Refunds can't exceed what was paid.")
        tx.set(booking_path(booking.id), dump(booking))
        return booking

    return await docs.run(attempt)
