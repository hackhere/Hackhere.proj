"""Reviews in the document store: `reviews/{id}`, one per stay.

A review's ID comes from its booking's, so a stay can be reviewed only once; the
booking ID itself isn't shown. Saving a review updates its hotel's `rating` and
`review_count` in the same transaction.
"""

import hashlib
from dataclasses import dataclass, replace
from datetime import datetime

from app.core.documents import Documents, Tx, dump, load
from app.features.hotel_details.catalogue_store import hotel_path


@dataclass(frozen=True)
class ReviewRecord:
    id: str
    booking_id: str
    hotel_id: str
    uid: str
    # As shown: first name and last initial ("Asha R.").
    author_name: str
    rating: int  # 1 to 5
    text: str  # can be empty: a rating only
    stayed_in: str  # the check-in month, YYYY-MM
    created_at: datetime
    # Hidden by an admin: the text isn't shown; the rating still counts.
    hidden: bool = False
    hidden_reason: str | None = None


class AlreadyReviewed(Exception):
    pass


def review_id(booking_id: str) -> str:
    return "rev_" + hashlib.sha256(booking_id.encode()).hexdigest()[:16]


def review_path(review: str) -> str:
    return f"reviews/{review}"


async def get_review(docs: Documents, review: str) -> ReviewRecord | None:
    data = await docs.get(review_path(review))
    return load(ReviewRecord, data) if data else None


async def reviews_for_hotel(docs: Documents, hotel_id: str) -> list[ReviewRecord]:
    """Newest first."""
    found = await docs.query("reviews", where=[("hotel_id", "==", hotel_id)])
    records = [load(ReviewRecord, doc.data) for doc in found]
    return sorted(records, key=lambda r: (r.created_at, r.id), reverse=True)


async def reviews_by(docs: Documents, uid: str) -> list[ReviewRecord]:
    found = await docs.query("reviews", where=[("uid", "==", uid)])
    return [load(ReviewRecord, doc.data) for doc in found]


async def add_review(docs: Documents, review: ReviewRecord) -> None:
    """Saves the review and counts its rating in the hotel's."""

    async def attempt(tx: Tx) -> None:
        if await tx.get(review_path(review.id)) is not None:
            raise AlreadyReviewed()
        hotel = await tx.get(hotel_path(review.hotel_id))
        tx.set(review_path(review.id), dump(review))
        if hotel is None:  # the hotel has left since the stay: nothing to count it in
            return
        count = int(hotel.get("review_count") or 0)
        average = float(hotel.get("rating") or 0)
        new_count = count + 1
        new_average = round((average * count + review.rating) / new_count, 2)
        tx.merge(hotel_path(review.hotel_id), {"rating": new_average, "review_count": new_count})

    await docs.run(attempt)


async def save_review(docs: Documents, review: ReviewRecord) -> None:
    """A change that doesn't touch the rating (hiding, removing the author)."""
    await docs.set(review_path(review.id), dump(review))


async def forget_author(docs: Documents, uid: str, new_owner: str) -> None:
    """For a deleted account: reviews stay, without the name or the account."""
    for review in await reviews_by(docs, uid):
        await save_review(docs, replace(review, uid=new_owner, author_name="Former guest"))
