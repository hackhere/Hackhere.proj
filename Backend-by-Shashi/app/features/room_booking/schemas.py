"""Bookings: the My bookings list (contract section 6a.1), and quotes, single bookings
and cancellation (v0.5 proposal, section 1)."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import Field

from app.features.hotel_details.service import MAX_GUESTS, MAX_ROOMS
from app.schemas.common import ApiModel


class BookingStatus(StrEnum):
    """The list only shows upcoming, completed and cancelled. Single bookings can also
    be waiting for payment, or expired (never paid)."""

    UPCOMING = "upcoming"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    PENDING_PAYMENT = "pendingPayment"
    EXPIRED = "expired"


class RefundStatus(StrEnum):
    NONE = "none"
    PROCESSING = "processing"
    REFUNDED = "refunded"


class BookingHotel(ApiModel):
    id: str
    name: str
    area: str
    city: str
    image_url: str


class Booking(ApiModel):
    id: str
    reference: str
    hotel: BookingHotel
    check_in: date
    check_out: date
    rooms: int
    guests: int
    # Rupees paid for the whole stay, after any offer.
    total_price: int
    status: BookingStatus


class BookingsResponse(ApiModel):
    """Newest check-in first."""

    bookings: list[Booking]


# Quotes


class QuoteRequest(ApiModel):
    hotel_id: Annotated[str, Field(min_length=1, max_length=100)]
    room_id: Annotated[str, Field(min_length=1, max_length=100)]
    check_in: date
    check_out: date
    rooms: Annotated[int, Field(ge=1, le=MAX_ROOMS)]
    guests: Annotated[int, Field(ge=1, le=MAX_GUESTS)]
    offer_code: Annotated[str | None, Field(max_length=40)] = None
    # A room picked on the floor plan (GET /hotels/{id}/rooms/{roomId}/layout). With
    # more than one room, the hotel assigns the others.
    room_number: Annotated[str | None, Field(min_length=1, max_length=10)] = None


class QuoteNight(ApiModel):
    date: date
    # Rupees for one room.
    price: int


class Quote(ApiModel):
    id: str
    hotel_id: str
    room_id: str
    check_in: date
    check_out: date
    rooms: int
    guests: int
    nights: list[QuoteNight]
    # Rupees: every night for every room, then the offer, then taxes.
    subtotal: int
    discount: int
    taxes: int
    total: int
    offer_code: str | None = None
    refundable: bool
    cancellation_policy: str
    expires_at: datetime
    room_number: str | None = None


class QuoteResponse(ApiModel):
    quote: Quote


# Booking


class BookRequest(ApiModel):
    quote_id: Annotated[str, Field(min_length=1, max_length=100)]


class BookingRoom(ApiModel):
    id: str
    name: str
    # The room picked on the floor plan; absent when the hotel assigns it.
    number: str | None = None


class BookingDetails(Booking):
    room: BookingRoom
    subtotal: int
    discount: int
    taxes: int
    offer_code: str | None = None
    refundable: bool
    cancellation_policy: str
    # While waiting for payment: the rooms are held until then.
    pay_by: datetime | None = None
    refund_status: RefundStatus
    # Rupees being or already refunded.
    refund_amount: int


class BookingResponse(ApiModel):
    booking: BookingDetails


class Cancellation(ApiModel):
    allowed: bool
    # Rupees.
    refund_amount: int
    penalty: int
    message: str | None = None


class CancellationResponse(ApiModel):
    cancellation: Cancellation
