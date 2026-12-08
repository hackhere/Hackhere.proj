"""Today's date in India, which every date rule in the API contract uses.

India has no daylight saving, so a fixed UTC+05:30 offset is exact and needs no
time-zone database (which Windows doesn't ship).
"""

from datetime import UTC, date, datetime, timedelta, timezone

INDIA = timezone(timedelta(hours=5, minutes=30), "IST")


def today_in_india() -> date:
    return datetime.now(INDIA).date()


def utc_now() -> datetime:
    """The current time in UTC, to the second (stored times then compare and sort
    the same as text and as times)."""
    return datetime.now(UTC).replace(microsecond=0)
