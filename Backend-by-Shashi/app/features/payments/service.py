"""Payment rules: confirm a booking only when the provider says the money arrived, and
send refunds without ever sending one twice.

Three ways a payment reaches us, all ending in `apply_payment`:

1. the app calls verify with checkout's result (fast, usually first);
2. the provider's webhook (works even if the app closed);
3. the jobs (`app/workers/jobs.py`), which ask the provider about anything unsettled.

Each payment counts once (`settle_payment` is idempotent), so any order is safe.
"""

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from app.core.documents import Documents
from app.core.errors import ApiError
from app.features.hotel_details.catalogue_store import catalogue_changed
from app.features.hotel_details.service import paise_to_rupees
from app.features.notifications.repository import NotificationStore
from app.features.notifications.schemas import NotificationKind
from app.features.room_booking import repository as store
from app.features.room_booking.repository import (
    BookingRecord,
    BookingState,
    RefundState,
    Settled,
)
from app.integrations.payments.gateway import GatewayError, GatewayPayment, PaymentGateway

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Checkout:
    """What the app hands to the provider's checkout."""

    key_id: str
    order_id: str
    amount_paise: int
    currency: str
    provider: str
    booking: BookingRecord


def _day(day: date) -> str:
    return f"{day.day} {day.strftime('%b')}"


def _rupees(paise: int) -> str:
    return f"₹{paise_to_rupees(paise):,}"


def payment_invalid(message: str = "This payment couldn't be checked.") -> ApiError:
    return ApiError(400, "payment_invalid", message)


def unavailable() -> ApiError:
    return ApiError(503, "payments_unavailable", "Payments are unavailable right now.")


class PaymentService:
    def __init__(
        self,
        docs: Documents,
        gateway: PaymentGateway,
        notifications: NotificationStore,
        *,
        now: datetime,
    ) -> None:
        self.docs = docs
        self.gateway = gateway
        self.notifications = notifications
        self.now = now

    # Starting and confirming

    async def start(self, booking: BookingRecord) -> Checkout:
        if booking.state is BookingState.CONFIRMED:
            raise ApiError(409, "already_paid", "This booking is already paid.")
        if booking.state is not BookingState.PENDING_PAYMENT:
            raise ApiError(409, "payment_window_closed", "This booking can't be paid any more.")
        assert booking.pay_by is not None
        if booking.pay_by <= self.now:
            await self.expire(booking)
            raise ApiError(
                409, "payment_window_closed", "The time to pay has passed. Please book again."
            )
        if booking.order_id is None:
            try:
                order = await self.gateway.create_order(
                    booking.total_paise,
                    receipt=booking.id,
                    notes={"booking_id": booking.id, "reference": booking.reference},
                )
            except GatewayError as exc:
                logger.error("order_failed", extra={"booking_id": booking.id, "error": str(exc)})
                raise unavailable() from exc
            booking = await store.attach_order(self.docs, booking.id, order.id)
        assert booking.order_id is not None
        return Checkout(
            key_id=self.gateway.key_id,
            order_id=booking.order_id,
            amount_paise=booking.total_paise,
            currency="INR",
            provider=self.gateway.name,
            booking=booking,
        )

    async def verify(
        self, booking: BookingRecord, order_id: str, payment_id: str, signature: str
    ) -> BookingRecord:
        """Checkout's success callback. The signature proves the IDs came from the
        provider; the provider is then asked what was actually paid."""
        if booking.order_id is None or order_id != booking.order_id:
            raise payment_invalid("This payment isn't for this booking.")
        if not self.gateway.checkout_signature_ok(order_id, payment_id, signature):
            raise payment_invalid()
        try:
            payment = await self.gateway.fetch_payment(payment_id)
        except GatewayError:
            # The webhook or the jobs will confirm it; the app shows "processing".
            logger.warning("verify_fetch_failed", extra={"booking_id": booking.id})
            return booking
        if payment.order_id != booking.order_id:
            raise payment_invalid("This payment isn't for this booking.")
        return await self.apply_payment(booking, payment)

    async def apply_payment(self, booking: BookingRecord, payment: GatewayPayment) -> BookingRecord:
        """Confirms the booking if this payment really paid for it."""
        if payment.currency != "INR" or payment.amount_paise != booking.total_paise:
            logger.error(
                "payment_amount_mismatch",
                extra={"booking_id": booking.id, "payment_id": payment.id},
            )
            raise payment_invalid("The amount paid doesn't match this booking.")
        if payment.status == "authorized":
            try:
                payment = await self.gateway.capture(payment.id, payment.amount_paise)
            except GatewayError:
                logger.warning("capture_failed", extra={"payment_id": payment.id})
                return booking
        if payment.status != "captured":
            return booking  # not paid (yet): the app keeps showing "processing"

        settled, result = await store.settle_payment(
            self.docs,
            booking.id,
            payment_id=payment.id,
            amount_paise=payment.amount_paise,
            now=self.now,
        )
        if result is Settled.CONFIRMED:
            catalogue_changed(self.docs)
            await self.notifications.add(
                settled.uid,
                NotificationKind.BOOKING,
                "Booking confirmed",
                f"{settled.hotel_name}, {_day(settled.check_in)} to {_day(settled.check_out)}. "
                f"Reference {settled.reference}.",
            )
        elif result is Settled.ROOM_GONE:
            await self.notifications.add(
                settled.uid,
                NotificationKind.BOOKING,
                "Booking not completed",
                f"The room at {settled.hotel_name} was taken before your payment arrived. "
                f"Your {_rupees(payment.amount_paise)} will be refunded.",
            )
            settled = await self.send_refund(settled)
        elif result is Settled.DUPLICATE:
            await self._refund_extra_payment(settled, payment)
        return settled

    # Refunds

    async def send_refund(self, booking: BookingRecord) -> BookingRecord:
        """Sends the refund the booking is owed, once. Safe to call again: it first
        looks for a refund already made for this booking."""
        owed = booking.refund_paise - booking.refunded_paise
        if booking.refund_state is not RefundState.PROCESSING or booking.refund_id or owed <= 0:
            return booking
        if booking.payment_id is None:
            return booking
        receipt = f"{booking.id}-refund"
        try:
            earlier = [
                r
                for r in await self.gateway.payment_refunds(booking.payment_id)
                if r.receipt == receipt
            ]
            refund = (
                earlier[0]
                if earlier
                else await self.gateway.refund(
                    booking.payment_id,
                    owed,
                    receipt=receipt,
                    notes={"booking_id": booking.id, "reference": booking.reference},
                )
            )
        except GatewayError as exc:
            # Stays "processing"; the jobs try again.
            logger.error("refund_failed", extra={"booking_id": booking.id, "error": str(exc)})
            return booking
        return await self.record_refund(booking, refund.id, refund.status, refund.amount_paise)

    async def record_refund(
        self, booking: BookingRecord, refund_id: str, status: str, amount_paise: int
    ) -> BookingRecord:
        if status == "processed":
            if booking.refund_state is RefundState.REFUNDED:
                return booking
            updated = await store.update_booking(
                self.docs,
                booking.id,
                refund_id=refund_id,
                refund_state=RefundState.REFUNDED,
                refunded_paise=min(booking.refunded_paise + amount_paise, booking.paid_paise),
            )
            await self.notifications.add(
                updated.uid,
                NotificationKind.BOOKING,
                "Refund sent",
                f"{_rupees(amount_paise)} for booking {updated.reference} is on its way "
                "to your account. Banks usually take 5 to 7 working days.",
            )
            return updated
        if status == "failed":
            logger.error("refund_rejected", extra={"booking_id": booking.id})
            return await store.update_booking(
                self.docs, booking.id, refund_id=refund_id, refund_state=RefundState.FAILED
            )
        return await store.update_booking(self.docs, booking.id, refund_id=refund_id)

    async def _refund_extra_payment(self, booking: BookingRecord, payment: GatewayPayment) -> None:
        """A second payment for an already-paid booking (two taps, two devices)."""
        path = f"payments/{payment.id}"
        if await self.docs.get(path) is not None:
            return
        try:
            refund = await self.gateway.refund(
                payment.id,
                payment.amount_paise,
                receipt=f"{payment.id}-dup",
                notes={"booking_id": booking.id, "reason": "duplicate payment"},
            )
        except GatewayError:
            logger.error("duplicate_refund_failed", extra={"payment_id": payment.id})
            return
        await self.docs.set(
            path,
            {
                "booking_id": booking.id,
                "amount_paise": payment.amount_paise,
                "duplicate": True,
                "refund_id": refund.id,
                "refund_status": refund.status,
            },
        )
        logger.warning("duplicate_payment_refunded", extra={"payment_id": payment.id})

    async def finish_cancellation(self, booking: BookingRecord) -> BookingRecord:
        """After `BookingService.cancel`: send the refund and tell the user."""
        if booking.state is not BookingState.CANCELLED:
            return booking
        due = booking.refund_paise - booking.refunded_paise
        await self.notifications.add(
            booking.uid,
            NotificationKind.BOOKING,
            "Booking cancelled",
            f"{booking.hotel_name}, {_day(booking.check_in)} to {_day(booking.check_out)}. "
            + (f"A refund of {_rupees(due)} is on its way." if due > 0 else "No refund is due."),
        )
        return await self.send_refund(booking)

    # Unpaid holds

    async def expire(self, booking: BookingRecord) -> BookingRecord | None:
        released = await store.release_hold(
            self.docs, booking.id, now=self.now, note="Not paid in time."
        )
        if released is not None:
            catalogue_changed(self.docs)
        return released

    async def settle_from_provider(self, booking: BookingRecord) -> BookingRecord:
        """Asks the provider whether the booking's order was paid, and applies it."""
        if booking.order_id is None:
            return booking
        payments = await self.gateway.order_payments(booking.order_id)
        for payment in payments:
            if payment.status in ("captured", "authorized"):
                try:
                    return await self.apply_payment(booking, payment)
                except ApiError:
                    continue  # a wrong amount is logged, never confirmed
        return booking

    # Webhooks

    async def handle_webhook(self, body: bytes, signature: str, event_id: str) -> None:
        if not signature or not self.gateway.webhook_signature_ok(body, signature):
            raise ApiError(400, "invalid_signature", "The webhook signature is wrong.")
        marker = f"paymentEvents/{event_id}"
        if await self.docs.get(marker) is not None:
            return  # delivered before
        event: dict[str, Any] = json.loads(body)
        kind = event.get("event", "")
        payload = event.get("payload", {})

        if kind in ("payment.captured", "payment.authorized", "order.paid"):
            entity = payload.get("payment", {}).get("entity", {})
            payment = GatewayPayment(
                id=entity["id"],
                order_id=entity.get("order_id"),
                amount_paise=int(entity["amount"]),
                currency=entity.get("currency", "INR"),
                status=entity["status"],
            )
            booking = await self._booking_for(payment.order_id, entity.get("notes"))
            if booking is None:
                logger.error("webhook_payment_unmatched", extra={"payment_id": payment.id})
            else:
                try:
                    await self.apply_payment(booking, payment)
                except ApiError:
                    pass  # logged in apply_payment; never confirmed
        elif kind in ("refund.processed", "refund.failed"):
            entity = payload.get("refund", {}).get("entity", {})
            found = await store.bookings_where(self.docs, "payment_id", entity.get("payment_id"))
            booking = next((b for b in found if b.refund_id in (None, entity.get("id"))), None)
            if booking is not None and entity.get("receipt") == f"{booking.id}-refund":
                await self.record_refund(
                    booking, entity["id"], entity["status"], int(entity["amount"])
                )
        await self.docs.set(marker, {"event": kind, "received_at": self.now.isoformat()})

    async def _booking_for(self, order_id: str | None, notes: Any) -> BookingRecord | None:
        if order_id:
            booking = await store.booking_for_order(self.docs, order_id)
            if booking is not None:
                return booking
        if isinstance(notes, dict) and notes.get("booking_id"):
            return await store.get_booking(self.docs, str(notes["booking_id"]))
        return None
