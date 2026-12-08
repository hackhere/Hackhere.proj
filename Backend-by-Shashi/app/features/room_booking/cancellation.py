"""Cancellation rules: what a cancelled booking gets back.

Each room type sets its rule; booking freezes a copy, so a hotel changing its rule
later never changes an existing booking.

- Non-refundable: nothing back.
- Refundable: everything back until `free_cancellation_hours` before check-in; after
  that, `late_cancellation_nights` nights' share of the total is kept.
- Once check-in time has passed, the app can't cancel: the guest contacts the hotel.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.core.clock import INDIA


@dataclass(frozen=True)
class Policy:
    refundable: bool
    free_cancellation_hours: int = 24
    late_cancellation_nights: int = 1


@dataclass(frozen=True)
class Terms:
    allowed: bool
    refund_paise: int
    penalty_paise: int
    # Why it isn't allowed, or what the user should know.
    reason: str | None = None


def policy_text(policy: Policy) -> str:
    if not policy.refundable:
        return "This rate can't be refunded."
    nights = policy.late_cancellation_nights
    after = "one night's price is charged" if nights == 1 else f"{nights} nights are charged"
    return (
        f"Free cancellation until {policy.free_cancellation_hours} hours before check-in. "
        f"After that, {after}."
    )


def check_in_at(check_in: date, check_in_time: str) -> datetime:
    hours, minutes = (int(part) for part in check_in_time.split(":"))
    return datetime.combine(check_in, time(hours, minutes), INDIA)


def refund_terms(
    policy: Policy,
    *,
    paid_paise: int,
    nights: int,
    check_in: date,
    check_in_time: str,
    now: datetime,
) -> Terms:
    """What cancelling a paid booking now would refund."""
    starts = check_in_at(check_in, check_in_time)
    if now >= starts:
        return Terms(False, 0, 0, "The stay has started. Please contact the hotel.")
    if not policy.refundable:
        return Terms(True, 0, paid_paise, "This rate can't be refunded.")
    if now <= starts - timedelta(hours=policy.free_cancellation_hours):
        return Terms(True, paid_paise, 0)
    share = min(policy.late_cancellation_nights, nights)
    penalty = min(paid_paise, round(paid_paise * share / nights))
    return Terms(True, paid_paise - penalty, penalty, policy_text(policy))
