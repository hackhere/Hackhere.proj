"""Admin and manager portal requests and responses (v0.5 proposal, section 5). Money is
in whole rupees, as everywhere in the API."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.features.suppliers.schemas import Draft, HotelContentOut
from app.schemas.common import ApiModel

Reason = Annotated[str, Field(min_length=1, max_length=1000)]


# Review


class QueueItem(ApiModel):
    kind: Literal["application", "hotel", "tour"]
    id: str
    title: str
    region_id: str | None = None
    submitted_at: datetime | None = None
    version: int


class QueueResponse(ApiModel):
    items: list[QueueItem]


class Decision(ApiModel):
    decision: Literal["approve", "reject"]
    version: int
    # Required to reject: the supplier sees it.
    reason: Reason | None = None

    @model_validator(mode="after")
    def _reason_to_reject(self) -> "Decision":
        if self.decision == "reject" and not self.reason:
            raise ValueError("Give a reason to reject.")
        return self


class ApplicationDetails(ApiModel):
    id: str
    status: str
    version: int
    uid: str
    email: str | None = None
    business_name: str
    contact_name: str
    contact_phone: str
    address: str
    region_ids: list[str]
    gstin: str | None = None
    note: str | None = None
    created_at: datetime
    reason: str | None = None
    org_id: str | None = None


class ApplicationDetailsResponse(ApiModel):
    application: ApplicationDetails


class HotelReview(ApiModel):
    draft: Draft
    org_name: str | None = None
    region_id: str | None = None
    # What guests see now, to compare with; absent for a new hotel.
    live: HotelContentOut | None = None


class HotelReviewResponse(ApiModel):
    review: HotelReview


class TourReview(ApiModel):
    id: str
    hotel_id: str
    hotel_name: str | None = None
    room_id: str | None = None
    kind: Literal["panorama", "model"]
    title: str
    status: str
    version: int
    file_url: str
    poster_url: str
    content_type: str
    size_bytes: int
    reason: str | None = None


class TourReviewResponse(ApiModel):
    tour: TourReview


# Users and access


class StaffAccess(ApiModel):
    uid: str
    email: str | None = None
    name: str | None = None
    roles: list[str]
    region_ids: list[str]
    org_id: str | None = None
    version: int


class StaffAccessResponse(ApiModel):
    user: StaffAccess


class StaffListResponse(ApiModel):
    users: list[StaffAccess]


class AccessChange(ApiModel):
    # Only staff roles; `supplier` comes from an approved application.
    roles: Annotated[list[Literal["manager", "admin"]], Field(max_length=2)]
    region_ids: Annotated[list[str], Field(max_length=50)] = []
    version: int


# Regions


class Region(ApiModel):
    id: str
    name: str
    cities: list[str]


class RegionsResponse(ApiModel):
    regions: list[Region]


CityName = Annotated[str, Field(min_length=1, max_length=100)]


class RegionChange(ApiModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    cities: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=100)]], Field(max_length=200)
    ]


# Offers


class AdminOffer(ApiModel):
    code: Annotated[str, Field(pattern=r"^[A-Z0-9]{3,20}$")]
    title: Annotated[str, Field(min_length=1, max_length=100)]
    benefit: Annotated[str, Field(min_length=1, max_length=100)]
    terms: Annotated[str, Field(min_length=1, max_length=2000)]
    image: Annotated[str, Field(min_length=1, max_length=500)]
    starts_on: date
    ends_on: date
    percent_off: Annotated[int | None, Field(ge=1, le=100)] = None
    amount_off: Annotated[int | None, Field(ge=1, le=1_000_000)] = None
    max_discount: Annotated[int | None, Field(ge=1, le=1_000_000)] = None
    min_spend: Annotated[int, Field(ge=0, le=10_000_000)] = 0
    cities: Annotated[list[str], Field(max_length=100)] = []
    hotel_ids: Annotated[list[str], Field(max_length=500)] = []
    per_user_limit: Annotated[int | None, Field(ge=1)] = 1
    total_limit: Annotated[int | None, Field(ge=1)] = None
    active: bool = True
    funded_by: Literal["platform", "hotel"] = "platform"
    # Read only: uses taken so far.
    used: int = 0

    @model_validator(mode="after")
    def _one_discount(self) -> "AdminOffer":
        if (self.percent_off is None) == (self.amount_off is None):
            raise ValueError("Give exactly one of percentOff and amountOff.")
        if self.ends_on < self.starts_on:
            raise ValueError("endsOn must not be before startsOn.")
        return self


class AdminOffersResponse(ApiModel):
    offers: list[AdminOffer]


class AdminOfferResponse(ApiModel):
    offer: AdminOffer


# Stats


class RegionStats(ApiModel):
    region_id: str | None
    region_name: str
    listed_hotels: int
    paid_bookings: int
    cancelled_bookings: int
    room_nights: int
    # Paid minus refunded, in rupees, for bookings made in the period.
    revenue: int


class StatsResponse(ApiModel):
    start: Annotated[date, Field(alias="from")]
    to: date
    regions: list[RegionStats]


# Switches and organisations


class Switches(ApiModel):
    bookings_paused: bool


class SwitchesChange(Switches):
    reason: Reason


class AdminOrganisation(ApiModel):
    id: str
    name: str
    owner_uid: str
    region_ids: list[str]
    contact_phone: str
    gstin: str | None = None
    suspended: bool
    hotel_ids: list[str]
    created_at: datetime


class AdminOrganisationsResponse(ApiModel):
    organisations: list[AdminOrganisation]


class AdminOrganisationResponse(ApiModel):
    organisation: AdminOrganisation


class SuspendChange(ApiModel):
    suspended: bool
    reason: Reason


class AssignHotel(ApiModel):
    hotel_id: str
    reason: Reason


# Audit


class AuditItem(ApiModel):
    id: str
    at: datetime
    actor_uid: str
    action: str
    target: str
    reason: str | None = None
    before: dict[str, object] | None = None
    after: dict[str, object] | None = None


class AuditResponse(ApiModel):
    entries: list[AuditItem]
