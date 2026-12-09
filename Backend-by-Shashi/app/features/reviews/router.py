"""Reviews: a hotel's on its page, a guest's own after a stay, and hiding by admins."""

from dataclasses import replace

from fastapi import APIRouter, Query, status

from app.core.documents import dump
from app.core.errors import ApiError, not_found
from app.core.security import CurrentUser
from app.deps import Catalogue, Now, Store, Today
from app.features.admin.service import log_change
from app.features.hotel_details.catalogue_store import catalogue_changed
from app.features.reviews import repository as store
from app.features.reviews.repository import ReviewRecord, review_id, review_path
from app.features.reviews.schemas import (
    SHOWN_REVIEWS,
    AdminReview,
    AdminReviewResponse,
    AdminReviewsResponse,
    HotelReview,
    HotelReviewsResponse,
    MyReview,
    MyReviewResponse,
    ReviewRequest,
    ReviewVisibility,
)
from app.features.room_booking.repository import BookingRecord, BookingState, get_booking
from app.features.staff.access import Admin
from app.schemas.common import ErrorResponse

router = APIRouter()
admin_router = APIRouter(prefix="/admin/reviews")

ERRORS: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409)
}


def author_name(full_name: str | None) -> str:
    """First name and last initial: "Asha Raman" is "Asha R."."""
    parts = (full_name or "").split()
    if not parts:
        return "Guest"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."


def to_mine(review: ReviewRecord) -> MyReview:
    return MyReview(
        id=review.id,
        rating=review.rating,
        text=review.text,
        stayed_in=review.stayed_in,
        created_at=review.created_at,
        hidden=review.hidden,
    )


def to_admin(review: ReviewRecord) -> AdminReview:
    return AdminReview(
        **to_mine(review).model_dump(by_alias=False),
        hotel_id=review.hotel_id,
        author_name=review.author_name,
        hidden_reason=review.hidden_reason,
    )


@router.get(
    "/hotels/{hotel_id}/reviews",
    response_model=HotelReviewsResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Read a hotel's reviews",
)
async def hotel_reviews(hotel_id: str, docs: Store, catalogue: Catalogue) -> HotelReviewsResponse:
    """The rating, how many guests rated it, and the newest written reviews (up to 20).
    Open to everyone."""
    hotel = catalogue.get_hotel(hotel_id)  # 404 for a hotel that isn't listed
    shown = [r for r in await store.reviews_for_hotel(docs, hotel_id) if r.text and not r.hidden]
    return HotelReviewsResponse(
        rating=hotel.rating,
        review_count=hotel.review_count,
        reviews=[
            HotelReview(
                id=r.id,
                author_name=r.author_name,
                rating=r.rating,
                text=r.text,
                stayed_in=r.stayed_in,
            )
            for r in shown[:SHOWN_REVIEWS]
        ],
    )


async def _own_booking(docs: Store, uid: str, booking_id: str) -> BookingRecord:
    booking = await get_booking(docs, booking_id)
    if booking is None or booking.uid != uid:
        raise not_found("No such booking.")
    return booking


@router.post(
    "/bookings/{booking_id}/review",
    status_code=status.HTTP_201_CREATED,
    response_model=MyReviewResponse,
    responses=ERRORS,
    summary="Review a stay",
)
async def review_stay(
    booking_id: str, body: ReviewRequest, user: CurrentUser, docs: Store, today: Today, now: Now
) -> MyReviewResponse:
    """Once per stay, from check-out day, for a paid stay that wasn't cancelled. The
    rating counts in the hotel's at once; written text is shown on the hotel's page
    under your first name and last initial."""
    booking = await _own_booking(docs, user["uid"], booking_id)
    if booking.state is not BookingState.CONFIRMED or booking.check_out > today:
        raise ApiError(409, "not_reviewable", "You can review a paid stay from its check-out day.")
    review = ReviewRecord(
        id=review_id(booking.id),
        booking_id=booking.id,
        hotel_id=booking.hotel_id,
        uid=user["uid"],
        author_name=author_name(booking.guest_name),
        rating=body.rating,
        text=body.text.strip(),
        stayed_in=booking.check_in.strftime("%Y-%m"),
        created_at=now,
    )
    try:
        await store.add_review(docs, review)
    except store.AlreadyReviewed as exc:
        raise ApiError(409, "already_reviewed", "You've already reviewed this stay.") from exc
    catalogue_changed(docs)
    return MyReviewResponse(review=to_mine(review))


@router.get(
    "/bookings/{booking_id}/review",
    response_model=MyReviewResponse,
    responses=ERRORS,
    summary="Read my review of a stay",
)
async def my_review(booking_id: str, user: CurrentUser, docs: Store) -> MyReviewResponse:
    """`404` until the stay is reviewed."""
    booking = await _own_booking(docs, user["uid"], booking_id)
    review = await store.get_review(docs, review_id(booking.id))
    if review is None:
        raise not_found("This stay hasn't been reviewed.")
    return MyReviewResponse(review=to_mine(review))


# Admins


@admin_router.get(
    "",
    response_model=AdminReviewsResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="List a hotel's reviews, hidden ones too",
)
async def admin_reviews(
    admin: Admin, docs: Store, hotel_id: str = Query(alias="hotelId")
) -> AdminReviewsResponse:
    reviews = await store.reviews_for_hotel(docs, hotel_id)
    return AdminReviewsResponse(reviews=[to_admin(r) for r in reviews])


@admin_router.put(
    "/{review}/visibility",
    response_model=AdminReviewResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Hide or show a review's text",
)
async def change_visibility(
    review: str, body: ReviewVisibility, admin: Admin, docs: Store, now: Now
) -> AdminReviewResponse:
    """Hiding keeps the rating in the hotel's; only the text stops showing. A reason is
    needed to hide. Logged in the audit."""
    record = await store.get_review(docs, review)
    if record is None:
        raise not_found("No such review.")
    if body.hidden and not (body.reason and body.reason.strip()):
        raise ApiError(400, "invalid_request", "Give a reason for hiding it.", field="reason")
    changed = replace(
        record,
        hidden=body.hidden,
        hidden_reason=body.reason.strip() if body.hidden and body.reason else None,
    )
    await log_change(
        docs,
        admin,
        "review.hide" if body.hidden else "review.show",
        review_path(record.id),
        now,
        lambda tx: tx.set(review_path(changed.id), dump(changed)),
        before={"hidden": record.hidden},
        after={"hidden": changed.hidden, "reason": changed.hidden_reason},
    )
    return AdminReviewResponse(review=to_admin(changed))
