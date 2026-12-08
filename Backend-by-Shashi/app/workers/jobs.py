"""Background jobs: release unpaid holds, settle payments the app never reported, and
see refunds through.

They run every minute inside the server when RUN_JOBS=true (the default), and on
request at `POST /api/v1/internal/jobs/run` with the `X-Jobs-Token` header, for a
scheduler such as Cloud Scheduler when the server runs on several machines or sleeps
between requests. Running them twice at once is safe: every step is a transaction
that does nothing when there's nothing left to do.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.documents import Documents
from app.features.notifications.repository import NotificationStore
from app.features.payments.service import PaymentService
from app.features.room_booking import repository as store
from app.features.room_booking.repository import BookingState, RefundState
from app.integrations.payments.gateway import GatewayError, PaymentGateway

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 60
# While the provider can't be reached, keep holds this much longer before releasing
# them, in case a payment went through that we can't see yet.
PROVIDER_GRACE = timedelta(hours=1)


@dataclass
class JobReport:
    confirmed: int = 0
    expired: int = 0
    refunds_checked: int = 0
    errors: int = 0


async def run_jobs(
    docs: Documents,
    gateway: PaymentGateway,
    notifications: NotificationStore,
    now: datetime,
) -> JobReport:
    report = JobReport()
    payments = PaymentService(docs, gateway, notifications, now=now)

    for booking in await store.bookings_in_state(docs, BookingState.PENDING_PAYMENT):
        try:
            provider_ok = True
            try:
                booking = await payments.settle_from_provider(booking)
            except GatewayError:
                provider_ok = False
                report.errors += 1
            if booking.state is BookingState.CONFIRMED:
                report.confirmed += 1
                continue
            due = booking.pay_by is not None and booking.pay_by <= now
            if due and (provider_ok or booking.pay_by + PROVIDER_GRACE <= now):  # type: ignore[operator]
                if await payments.expire(booking) is not None:
                    report.expired += 1
        except Exception:
            report.errors += 1
            logger.exception("hold_job_failed", extra={"booking_id": booking.id})

    for booking in await store.bookings_where(docs, "refund_state", RefundState.PROCESSING.value):
        try:
            report.refunds_checked += 1
            if booking.refund_id is None:
                await payments.send_refund(booking)
            else:
                refund = await gateway.fetch_refund(booking.refund_id)
                if refund.status in ("processed", "failed"):
                    await payments.record_refund(
                        booking, refund.id, refund.status, refund.amount_paise
                    )
        except Exception:
            report.errors += 1
            logger.exception("refund_job_failed", extra={"booking_id": booking.id})
    return report


async def run_forever() -> None:
    """The in-server loop; `app/main.py` starts it when RUN_JOBS=true."""
    from app.core.clock import utc_now
    from app.deps import get_documents, get_gateway, get_notification_store

    while True:
        try:
            report = await run_jobs(
                await get_documents(), get_gateway(), get_notification_store(), utc_now()
            )
            if report.confirmed or report.expired or report.errors:
                logger.info("jobs_ran", extra=vars(report))
        except Exception:
            logger.exception("jobs_failed")
        await asyncio.sleep(INTERVAL_SECONDS)
