"""Reviews: guests rate a stay after it, and hotel pages show them."""

from datetime import datetime
from typing import Annotated

from pydantic import Field

from app.schemas.common import ApiModel

MAX_REVIEW_TEXT = 2000
SHOWN_REVIEWS = 20


class ReviewRequest(ApiModel):
    rating: Annotated[int, Field(ge=1, le=5)]
    # Optional: a rating alone counts, without a written review.
    text: Annotated[str, Field(max_length=MAX_REVIEW_TEXT)] = ""


class HotelReview(ApiModel):
    id: str
    author_name: str
    rating: int
    text: str
    # The month of the stay, YYYY-MM.
    stayed_in: str


class HotelReviewsResponse(ApiModel):
    """The hotel's rating and the newest written reviews. `reviews` can be empty while
    `reviewCount` isn't: ratings without text, or hidden ones."""

    rating: float
    review_count: int
    reviews: list[HotelReview]


class MyReview(ApiModel):
    id: str
    rating: int
    text: str
    stayed_in: str
    created_at: datetime
    # Hidden by the team: only you see the text; the rating still counts.
    hidden: bool


class MyReviewResponse(ApiModel):
    review: MyReview


# Admins


class AdminReview(MyReview):
    hotel_id: str
    author_name: str
    hidden_reason: str | None = None


class AdminReviewsResponse(ApiModel):
    reviews: list[AdminReview]


class ReviewVisibility(ApiModel):
    hidden: bool
    reason: Annotated[str | None, Field(max_length=500)] = None


class AdminReviewResponse(ApiModel):
    review: AdminReview
