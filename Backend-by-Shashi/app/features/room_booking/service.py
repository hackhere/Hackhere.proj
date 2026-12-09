"""Booking rules: quotes, bookings, the app's view of them, and cancellation.

The flow (v0.5 proposal, section 1):

1. A quote prices a stay with the server's prices and any offer. It holds nothing and
   lasts `QUOTE_MINUTES`.
2. Booking a quote holds the rooms for `HOLD_MINUTES` while the user pays.
3. Payment (`features/payments/`) confirms it; an unpaid hold is released by the
   jobs in `app/workers/`.
4. A confirmed booking can be cancelled; its refund follows the frozen policy.
"""

import secrets
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.core.config import TaxSlab
from app.core.documents import Documents
from app.core.errors import ApiError, invalid_request, not_found
from app.features.hotel_details.catalogue_store import (
    catalogue_changed,
    night_path,
    units_taken,
)
from app.features.hotel_details.repository import PhotoRecord
from app.features.hotel_details.schemas import Availability
from app.features.hotel_details.service import CatalogueService, Stay, paise_to_rupees
from app.features.offers import repository as offers
from app.features.offers.service import OfferNotApplicable, discount_paise, normalise_code
from app.features.room_booking import repository as store
from app.features.room_booking.cancellation import Policy, Terms, policy_text, refund_terms
from app.features.room_booking.repository import (
    BookingRecord,
    BookingState,
    Price,
    QuoteRecord,
    RefundState,
)
from app.features.room_booking.schemas import (
    Booking,
    BookingDetails,
    BookingHotel,
    BookingRoom,
    BookingStatus,
    Cancellation,
    Quote,
    QuoteNight,
    RefundStatus,
)

QUOTE_MINUTES = 15
HOLD_MINUTES = 15
# No 0/O, 1/I/L or U, so references read clearly over the phone.
REFERENCE_LETTERS = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


def new_reference() -> str:
    return "TV-" + "".join(secrets.choice(REFERENCE_LETTERS) for _ in range(6))


def _round_paise(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def taxes_paise(
    nightly: list[int], rooms: int, discount: int, subtotal: int, slabs: list[TaxSlab]
) -> int:
    """Tax per room night, at the slab for that night's price, on the price after the
    night's share of the discount."""
    if not slabs or subtotal == 0:
        return 0
    kept = Decimal(subtotal - discount) / subtotal
    total = Decimal(0)
    for price in nightly:
        slab = next(
            (s for s in slabs if s.up_to_paise is None or price <= s.up_to_paise), slabs[-1]
        )
        total += Decimal(price) * kept * slab.percent / 100
    return _round_paise(total * rooms)


# The app's view


def app_status(booking: BookingRecord, today: date) -> BookingStatus:
    match booking.state:
        case BookingState.PENDING_PAYMENT:
            return BookingStatus.PENDING_PAYMENT
        case BookingState.EXPIRED:
            return BookingStatus.EXPIRED
        case BookingState.CANCELLED:
            return BookingStatus.CANCELLED
    # The stay is over on its check-out day.
    return BookingStatus.COMPLETED if booking.check_out <= today else BookingStatus.UPCOMING


def refund_status(booking: BookingRecord) -> RefundStatus:
    if booking.refund_state is RefundState.REFUNDED:
        return RefundStatus.REFUNDED
    if booking.refund_state in (RefundState.PROCESSING, RefundState.FAILED):
        # A failed refund is support's job; to the user it is still on its way.
        return RefundStatus.PROCESSING
    return RefundStatus.NONE


def to_booking(booking: BookingRecord, catalogue: CatalogueService, today: date) -> Booking:
    return Booking(
        id=booking.id,
        reference=booking.reference,
        hotel=BookingHotel(
            id=booking.hotel_id,
            name=booking.hotel_name,
            area=booking.hotel_area,
            city=booking.hotel_city,
            image_url=catalogue.image_url(PhotoRecord(booking.hotel_image)),
        ),
        check_in=booking.check_in,
        check_out=booking.check_out,
        rooms=booking.rooms,
        guests=booking.guests,
        total_price=paise_to_rupees(booking.total_paise),
        status=app_status(booking, today),
    )


def to_details(booking: BookingRecord, catalogue: CatalogueService, today: date) -> BookingDetails:
    price = booking.price
    return BookingDetails(
        **to_booking(booking, catalogue, today).model_dump(by_alias=False),
        room=BookingRoom(id=booking.room_id, name=booking.room_name, number=booking.room_number),
        subtotal=paise_to_rupees(price.subtotal_paise),
        discount=paise_to_rupees(price.discount_paise),
        taxes=paise_to_rupees(price.taxes_paise),
        offer_code=price.offer_code,
        refundable=booking.policy.refundable,
        cancellation_policy=policy_text(booking.policy),
        pay_by=booking.pay_by if booking.state is BookingState.PENDING_PAYMENT else None,
        refund_status=refund_status(booking),
        refund_amount=paise_to_rupees(booking.refund_paise),
    )


def my_bookings(
    records: list[BookingRecord], catalogue: CatalogueService, today: date
) -> list[Booking]:
    """Paid bookings only (v0.4 section 3.4), newest check-in first."""
    shown = (r for r in records if r.state in (BookingState.CONFIRMED, BookingState.CANCELLED))
    ordered = sorted(shown, key=lambda r: (r.check_in, r.id), reverse=True)
    return [to_booking(r, catalogue, today) for r in ordered]


def to_quote(quote: QuoteRecord) -> Quote:
    price = quote.price
    nights = [quote.check_in + timedelta(days=i) for i in range(len(price.nightly_paise))]
    return Quote(
        id=quote.id,
        hotel_id=quote.hotel_id,
        room_id=quote.room_id,
        check_in=quote.check_in,
        check_out=quote.check_out,
        rooms=quote.rooms,
        guests=quote.guests,
        nights=[
            QuoteNight(date=night, price=paise_to_rupees(paise))
            for night, paise in zip(nights, price.nightly_paise, strict=True)
        ],
        subtotal=paise_to_rupees(price.subtotal_paise),
        discount=paise_to_rupees(price.discount_paise),
        taxes=paise_to_rupees(price.taxes_paise),
        total=paise_to_rupees(price.total_paise),
        offer_code=price.offer_code,
        refundable=quote.policy.refundable,
        cancellation_policy=policy_text(quote.policy),
        expires_at=quote.expires_at,
        room_number=quote.room_number,
    )


def cancellation_terms(booking: BookingRecord, now: datetime) -> Terms:
    if booking.state is BookingState.PENDING_PAYMENT:
        return Terms(True, 0, 0, "Nothing has been paid, so nothing is charged.")
    if booking.state is not BookingState.CONFIRMED:
        return Terms(False, 0, 0, "This booking can't be cancelled.")
    return refund_terms(
        booking.policy,
        paid_paise=booking.paid_paise,
        nights=len(booking.nights),
        check_in=booking.check_in,
        check_in_time=booking.check_in_time,
        now=now,
    )


def to_cancellation(terms: Terms) -> Cancellation:
    return Cancellation(
        allowed=terms.allowed,
        refund_amount=paise_to_rupees(terms.refund_paise),
        penalty=paise_to_rupees(terms.penalty_paise),
        message=terms.reason,
    )


# Errors the app sees


def sold_out() -> ApiError:
    return ApiError(409, "sold_out", "This room was just taken. Please choose another.")


def room_taken(number: str | None) -> ApiError:
    room = f"Room {number}" if number else "The room you picked"
    return ApiError(
        409,
        "room_taken",
        f"{room} was just taken for these dates. Please pick another.",
        field="roomNumber",
    )


def _booking_error(exc: store.BookingError) -> ApiError:
    match exc:
        case store.QuoteMissing():
            return not_found("This quote doesn't exist.")
        case store.QuoteExpired():
            return ApiError(409, "quote_expired", "This price has expired. Please check again.")
        case store.QuoteUsed():
            return ApiError(409, "quote_used", "This quote has already been booked.")
        case store.KeyReused():
            return ApiError(
                409,
                "idempotency_key_reused",
                "This Idempotency-Key was used for a different booking.",
                field="Idempotency-Key",
            )
        case store.SoldOut():
            return sold_out()
        case store.RoomNumberTaken():
            return room_taken(None)
        case store.NotBookable():
            return not_found("This hotel or room isn't listed any more.")
        case store.BookingsPaused():
            return ApiError(503, "bookings_paused", "New bookings are paused for a short while.")
        case store.OfferUsedUp():
            return ApiError(
                409,
                "offer_unavailable",
                "This offer can't be used any more. Please get a new price.",
            )
    return ApiError(409, "conflict", "This booking couldn't be made.")


class BookingService:
    def __init__(
        self,
        docs: Documents,
        catalogue: CatalogueService,
        *,
        now: datetime,
        today: date,
        tax_slabs: list[TaxSlab],
    ) -> None:
        self.docs = docs
        self.catalogue = catalogue
        self.now = now
        self.today = today
        self.tax_slabs = tax_slabs

    async def quote(
        self,
        uid: str,
        hotel_id: str,
        room_id: str,
        stay: Stay,
        offer_code: str | None,
        room_number: str | None = None,
    ) -> QuoteRecord:
        hotel = self.catalogue.get_hotel(hotel_id)
        room = next((r for r in hotel.rooms if r.id == room_id), None)
        if room is None:
            raise not_found("This hotel doesn't offer that room.")
        priced = self.catalogue.price_room(room, stay)
        if priced.availability is Availability.TOO_SMALL:
            raise invalid_request("These rooms can't take that many guests.", field="guests")
        if priced.availability is not Availability.AVAILABLE:
            raise sold_out()
        if room_number is not None:
            if stay.rooms != 1:
                raise invalid_request("Pick a room number only for one room.", field="roomNumber")
            if room_number not in {unit.number for unit in room.units}:
                raise invalid_request(
                    "This room type has no room with that number.", field="roomNumber"
                )
            nights = await self.docs.get_many(
                [night_path(hotel.id, room.id, night) for night in stay.nights]
            )
            if room_number in units_taken([n for n in nights if n is not None]):
                raise room_taken(room_number)

        repo = self.catalogue.repository
        nightly = [repo.nightly_price_paise(room, night) for night in stay.nights]
        assert all(p is not None for p in nightly)  # an available room has prices
        nightly_paise = [p for p in nightly if p is not None]
        subtotal = sum(nightly_paise) * stay.rooms

        code, discount = None, 0
        if offer_code and offer_code.strip():
            code = normalise_code(offer_code)
            offer = await offers.get_offer(self.docs, code)
            try:
                discount = discount_paise(
                    offer,
                    hotel=hotel,
                    subtotal_paise=subtotal,
                    today=self.today,
                    user_uses=await offers.uses_by(self.docs, code, uid),
                )
            except OfferNotApplicable as exc:
                raise ApiError(400, "offer_not_applicable", exc.reason, field="offerCode") from exc

        taxes = taxes_paise(nightly_paise, stay.rooms, discount, subtotal, self.tax_slabs)
        # Charged in whole rupees, so the total shown is exactly the amount paid.
        total = paise_to_rupees(subtotal - discount + taxes) * 100
        quote = QuoteRecord(
            id=new_id("qte"),
            uid=uid,
            hotel_id=hotel.id,
            room_id=room.id,
            check_in=stay.check_in,
            check_out=stay.check_out,
            rooms=stay.rooms,
            guests=stay.guests,
            price=Price(tuple(nightly_paise), subtotal, discount, taxes, total, code),
            policy=Policy(
                refundable=room.refundable,
                free_cancellation_hours=room.free_cancellation_hours,
                late_cancellation_nights=room.late_cancellation_nights,
            ),
            created_at=self.now,
            expires_at=self.now + timedelta(minutes=QUOTE_MINUTES),
            room_number=room_number,
        )
        await store.save_quote(self.docs, quote)
        return quote

    async def book(
        self, uid: str, quote_id: str, key: str, guest_name: str | None
    ) -> tuple[BookingRecord, bool]:
        for _ in range(3):  # a new reference if one is (very rarely) taken
            try:
                result = await store.create_booking(
                    self.docs,
                    quote_id=quote_id,
                    uid=uid,
                    key=key,
                    booking_id=new_id("bkg"),
                    reference=new_reference(),
                    guest_name=guest_name,
                    now=self.now,
                    hold=timedelta(minutes=HOLD_MINUTES),
                )
            except store.ReferenceTaken:
                continue
            except store.BookingError as exc:
                raise _booking_error(exc) from exc
            catalogue_changed(self.docs)
            return result
        raise ApiError(503, "service_unavailable", "Please try booking again.")

    async def own_booking(self, uid: str, booking_id: str) -> BookingRecord:
        """The user's own booking; anyone else's is reported as not found."""
        booking = await store.get_booking(self.docs, booking_id)
        if booking is None or booking.uid != uid:
            raise not_found("No such booking.")
        return booking

    async def cancel(self, booking: BookingRecord) -> BookingRecord:
        """Cancels now. A booking awaiting payment just gives its rooms back; a paid one
        is marked for its refund, which the payment module then sends."""
        terms = cancellation_terms(booking, self.now)
        if not terms.allowed:
            raise ApiError(409, "cannot_cancel", terms.reason or "This can't be cancelled.")
        if booking.state is BookingState.PENDING_PAYMENT:
            released = await store.release_hold(
                self.docs, booking.id, now=self.now, note="Cancelled before payment."
            )
            catalogue_changed(self.docs)
            if released is not None:
                return released
            # It changed meanwhile (paid or expired): answer with what it is now.
            current = await store.get_booking(self.docs, booking.id)
            assert current is not None
            if current.state is not BookingState.CONFIRMED:
                return current
            booking = current
            terms = cancellation_terms(booking, self.now)
        try:
            cancelled = await store.cancel_paid(
                self.docs,
                booking.id,
                refund_paise=terms.refund_paise,
                now=self.now,
                note="Cancelled by the guest.",
            )
        except store.WrongState as exc:
            raise ApiError(409, "cannot_cancel", "This booking can't be cancelled.") from exc
        catalogue_changed(self.docs)
        return cancelled
