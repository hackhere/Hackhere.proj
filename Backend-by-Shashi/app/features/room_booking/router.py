"""Quotes, bookings and cancellation (contract section 6a.1, v0.5 proposal section 1)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response, status

from app.core.errors import invalid_request
from app.core.security import CurrentUser, get_identity
from app.deps import Catalogue, Now, Store, Today, get_booking_service, get_payment_service
from app.features.authentication.identity import IdentityError, IdentityProvider
from app.features.hotel_details.service import validate_stay
from app.features.payments.service import PaymentService
from app.features.room_booking import repository as store
from app.features.room_booking.schemas import (
    BookingResponse,
    BookingsResponse,
    BookRequest,
    CancellationResponse,
    QuoteRequest,
    QuoteResponse,
)
from app.features.room_booking.service import (
    BookingService,
    cancellation_terms,
    my_bookings,
    to_cancellation,
    to_details,
    to_quote,
)
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/bookings")
quotes_router = APIRouter(prefix="/quotes")

Bookings = Annotated[BookingService, Depends(get_booking_service)]
Payments = Annotated[PaymentService, Depends(get_payment_service)]
Identity = Annotated[IdentityProvider, Depends(get_identity)]

ERRORS: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorResponse} for code in (400, 401, 404, 409, 503)
}


@quotes_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=QuoteResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Price a stay",
)
async def create_quote(
    body: QuoteRequest, user: CurrentUser, bookings: Bookings, today: Today
) -> QuoteResponse:
    """Prices the stay with the server's prices and any offer code. Holds nothing; the
    price is kept for this quote until `expiresAt`."""
    stay = validate_stay(body.check_in, body.check_out, body.rooms, body.guests, today)
    quote = await bookings.quote(
        user["uid"], body.hotel_id, body.room_id, stay, body.offer_code, body.room_number
    )
    return QuoteResponse(quote=to_quote(quote))


@router.get("", response_model=BookingsResponse, summary="List my bookings")
async def list_bookings(
    user: CurrentUser, docs: Store, catalogue: Catalogue, today: Today
) -> BookingsResponse:
    """Paid bookings (upcoming, completed and cancelled), newest check-in first."""
    records = await store.bookings_for_user(docs, user["uid"])
    return BookingsResponse(bookings=my_bookings(records, catalogue, today))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingResponse,
    response_model_exclude_none=True,
    responses={**ERRORS, 200: {"model": BookingResponse, "description": "A retry"}},
    summary="Book a quote",
)
async def book(
    body: BookRequest,
    response: Response,
    user: CurrentUser,
    bookings: Bookings,
    identity: Identity,
    catalogue: Catalogue,
    today: Today,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> BookingResponse:
    """Holds the rooms while the user pays. Send a new random `Idempotency-Key` per tap
    on "Book" and the same one on retries: a retry gets the same booking back (200)."""
    key = (idempotency_key or "").strip()
    if not key or len(key) > 200:
        raise invalid_request(
            "Send an Idempotency-Key header (1 to 200 characters).", field="Idempotency-Key"
        )
    try:
        account = await identity.get_account(user["uid"])
    except IdentityError:
        account = None
    booking, created = await bookings.book(
        user["uid"], body.quote_id, key, account.full_name if account else None
    )
    if not created:
        response.status_code = status.HTTP_200_OK
    return BookingResponse(booking=to_details(booking, catalogue, today))


@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Get one of my bookings",
)
async def get_booking(
    booking_id: str, user: CurrentUser, bookings: Bookings, catalogue: Catalogue, today: Today
) -> BookingResponse:
    booking = await bookings.own_booking(user["uid"], booking_id)
    return BookingResponse(booking=to_details(booking, catalogue, today))


@router.get(
    "/{booking_id}/cancellation",
    response_model=CancellationResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Preview cancelling",
)
async def preview_cancellation(
    booking_id: str, user: CurrentUser, bookings: Bookings, now: Now
) -> CancellationResponse:
    """What cancelling now would refund, under the policy the booking was made with."""
    booking = await bookings.own_booking(user["uid"], booking_id)
    return CancellationResponse(cancellation=to_cancellation(cancellation_terms(booking, now)))


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Cancel a booking",
)
async def cancel_booking(
    booking_id: str,
    user: CurrentUser,
    bookings: Bookings,
    payments: Payments,
    catalogue: Catalogue,
    today: Today,
) -> BookingResponse:
    """Cancels and frees the rooms. A paid booking's refund starts at once:
    `refundStatus` is `processing`, then `refunded`."""
    booking = await bookings.own_booking(user["uid"], booking_id)
    cancelled = await payments.finish_cancellation(await bookings.cancel(booking))
    return BookingResponse(booking=to_details(cancelled, catalogue, today))
