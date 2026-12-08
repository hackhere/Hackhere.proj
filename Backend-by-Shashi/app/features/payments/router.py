"""Paying for a booking, the provider's webhook, and the jobs endpoint."""

import hashlib
import hmac
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, status

from app.core.config import settings
from app.core.errors import ApiError, not_found
from app.core.security import CurrentUser, get_identity
from app.deps import (
    Catalogue,
    Gateway,
    Notifications,
    Now,
    Store,
    Today,
    get_booking_service,
    get_payment_service,
)
from app.features.authentication.identity import IdentityError, IdentityProvider
from app.features.payments.schemas import (
    DevPayment,
    PaymentStart,
    PaymentStartResponse,
    Prefill,
    VerifyRequest,
)
from app.features.payments.service import PaymentService
from app.features.room_booking.schemas import BookingResponse
from app.features.room_booking.service import BookingService, to_details
from app.integrations.payments.mock import MockGateway
from app.schemas.common import ErrorResponse
from app.workers.jobs import run_jobs

router = APIRouter()
dev_router = APIRouter(prefix="/dev")
internal_router = APIRouter(prefix="/internal", include_in_schema=False)

Bookings = Annotated[BookingService, Depends(get_booking_service)]
Payments = Annotated[PaymentService, Depends(get_payment_service)]
Identity = Annotated[IdentityProvider, Depends(get_identity)]

ERRORS: dict[int | str, dict[str, Any]] = {
    code: {"model": ErrorResponse} for code in (400, 401, 404, 409, 503)
}


@router.post(
    "/bookings/{booking_id}/payment",
    response_model=PaymentStartResponse,
    responses=ERRORS,
    summary="Start paying for a booking",
)
async def start_payment(
    booking_id: str,
    user: CurrentUser,
    bookings: Bookings,
    payments: Payments,
    identity: Identity,
) -> PaymentStartResponse:
    """Creates (or reuses) the booking's payment order. Open Razorpay Checkout with
    these values."""
    booking = await bookings.own_booking(user["uid"], booking_id)
    checkout = await payments.start(booking)
    try:
        account = await identity.get_account(user["uid"])
    except IdentityError:
        account = None
    assert checkout.booking.pay_by is not None
    return PaymentStartResponse(
        payment=PaymentStart(
            provider=checkout.provider,
            key_id=checkout.key_id,
            order_id=checkout.order_id,
            amount_paise=checkout.amount_paise,
            currency=checkout.currency,
            booking_id=booking.id,
            pay_by=checkout.booking.pay_by,
            prefill=Prefill(
                name=account.full_name if account else None,
                email=account.email if account else user["email"],
                contact=f"+91{account.phone}" if account else None,
            ),
        )
    )


@router.post(
    "/bookings/{booking_id}/payment/verify",
    response_model=BookingResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Confirm a payment from checkout",
)
async def verify_payment(
    booking_id: str,
    body: VerifyRequest,
    user: CurrentUser,
    bookings: Bookings,
    payments: Payments,
    catalogue: Catalogue,
    today: Today,
) -> BookingResponse:
    """Send checkout's success values. The status is `upcoming` once paid. If it is
    still `pendingPayment`, the payment is processing: check again in a few seconds."""
    booking = await bookings.own_booking(user["uid"], booking_id)
    booking = await payments.verify(
        booking, body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature
    )
    return BookingResponse(booking=to_details(booking, catalogue, today))


@router.post("/payments/webhook", include_in_schema=False)
async def payment_webhook(
    request: Request,
    payments: Payments,
    signature: Annotated[str | None, Header(alias="X-Razorpay-Signature")] = None,
    event_id: Annotated[str | None, Header(alias="X-Razorpay-Event-Id")] = None,
) -> dict[str, str]:
    """Razorpay's notifications. Checked against the webhook secret on the raw body."""
    body = await request.body()
    await payments.handle_webhook(
        body, signature or "", event_id or hashlib.sha256(body).hexdigest()
    )
    return {"status": "ok"}


@dev_router.post(
    "/payments/{order_id}/pay",
    response_model=DevPayment,
    summary="Pay with the mock provider (local only)",
)
async def mock_pay(order_id: str, gateway: Gateway, capture: bool = True) -> DevPayment:
    """Stands in for Razorpay Checkout while PAYMENT_PROVIDER=mock: send what this
    returns to `/payment/verify`. Doesn't exist with real payments."""
    if not isinstance(gateway, MockGateway) or settings.app_env == "production":
        raise not_found("Not found.")
    try:
        payment_id, signature = gateway.pay(order_id, capture=capture)
    except KeyError as exc:
        raise not_found("No such order.") from exc
    return DevPayment(
        razorpay_order_id=order_id,
        razorpay_payment_id=payment_id,
        razorpay_signature=signature,
    )


@internal_router.post("/jobs/run", status_code=status.HTTP_200_OK)
async def run_jobs_now(
    docs: Store,
    gateway: Gateway,
    notifications: Notifications,
    now: Now,
    token: Annotated[str | None, Header(alias="X-Jobs-Token")] = None,
) -> dict[str, int]:
    """For a scheduler: runs the background jobs once."""
    expected = settings.jobs_token.get_secret_value() if settings.jobs_token else None
    if expected is None or token is None or not hmac.compare_digest(token, expected):
        raise ApiError(404, "not_found", "Not found.")
    return asdict(await run_jobs(docs, gateway, notifications, now))
