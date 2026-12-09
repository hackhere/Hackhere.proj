"""Supplier portal requests and responses (v0.5 proposal, section 4). Money is in
whole rupees, as everywhere in the API."""

import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.schemas.common import Amenity, ApiModel

Text = Annotated[str, Field(min_length=1, max_length=200)]
LongText = Annotated[str, Field(min_length=1, max_length=4000)]
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# Applications


class ApplicationRequest(ApiModel):
    business_name: Text
    contact_name: Text
    contact_phone: Annotated[str, Field(pattern=r"^[6-9]\d{9}$")]
    address: Annotated[str, Field(min_length=1, max_length=500)]
    region_ids: Annotated[list[str], Field(min_length=1, max_length=20)]
    gstin: Annotated[str | None, Field(pattern=r"^[0-9A-Z]{15}$")] = None
    note: Annotated[str | None, Field(max_length=2000)] = None


class Application(ApiModel):
    id: str
    status: str
    business_name: str
    region_ids: list[str]
    created_at: datetime
    version: int
    reason: str | None = None


class ApplicationResponse(ApiModel):
    application: Application


class ApplicationsResponse(ApiModel):
    applications: list[Application]


# Organisation


class Member(ApiModel):
    uid: str
    role: Literal["owner", "staff"]
    name: str | None = None
    email: str | None = None


class Organisation(ApiModel):
    id: str
    name: str
    region_ids: list[str]
    suspended: bool
    members: list[Member]


class OrganisationResponse(ApiModel):
    organisation: Organisation


class AddStaffRequest(ApiModel):
    email: Annotated[str, Field(min_length=3, max_length=254)]


# Hotels


class PhotoIn(ApiModel):
    # An upload's ID (`upl_...`) for a new photo, or a `file` from an earlier response.
    file: Annotated[str, Field(min_length=1, max_length=1000)]
    caption: Annotated[str | None, Field(max_length=200)] = None


class PhotoOut(PhotoIn):
    image_url: str


class LocationIn(ApiModel):
    latitude: Annotated[float, Field(ge=-90, le=90)]
    longitude: Annotated[float, Field(ge=-180, le=180)]


class UnitIn(ApiModel):
    """One numbered room, for the floor plan guests pick from."""

    number: Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{1,10}$")]
    floor: Annotated[int, Field(ge=0, le=200)]  # 0 is the ground floor


class RoomIn(ApiModel):
    # Leave out for a new room type; keep it to change an existing one.
    id: Annotated[str | None, Field(max_length=100)] = None
    name: Text
    description: Annotated[str | None, Field(max_length=1000)] = None
    max_guests: Annotated[int, Field(ge=1, le=12)]
    beds: Text
    total_rooms: Annotated[int, Field(ge=1, le=1000)]
    price_per_night: Annotated[int, Field(ge=1, le=10_000_000)]
    weekend_price_per_night: Annotated[int | None, Field(ge=1, le=10_000_000)] = None
    refundable: bool
    free_cancellation_hours: Annotated[int, Field(ge=0, le=720)] = 24
    late_cancellation_nights: Annotated[int, Field(ge=1, le=30)] = 1
    photos: Annotated[list[PhotoIn], Field(max_length=20)] = []
    # The numbered rooms of this type, one for each of `totalRooms`. Leave empty when
    # the hotel assigns rooms itself: guests then get no floor plan for this type.
    units: Annotated[list[UnitIn], Field(max_length=1000)] = []


class RoomOut(RoomIn):
    id: str
    photos: list[PhotoOut]  # type: ignore[assignment]


class HotelContentIn(ApiModel):
    name: Text
    area: Text
    city: Text
    address: Annotated[str, Field(min_length=1, max_length=500)]
    location: LocationIn
    description: LongText
    amenities: list[Amenity] = []
    photos: Annotated[list[PhotoIn], Field(max_length=30)] = []
    check_in_time: str = "14:00"
    check_out_time: str = "11:00"
    policies: Annotated[list[Annotated[str, Field(max_length=300)]], Field(max_length=20)] = []
    rooms: Annotated[list[RoomIn], Field(max_length=30)] = []
    # How many floors the building has; needed once any room type has numbered rooms.
    floors: Annotated[int | None, Field(ge=1, le=200)] = None

    @field_validator("check_in_time", "check_out_time")
    @classmethod
    def _time(cls, value: str) -> str:
        if not TIME.match(value):
            raise ValueError("Use HH:MM, 24-hour.")
        return value


class HotelContentOut(HotelContentIn):
    photos: list[PhotoOut]  # type: ignore[assignment]
    rooms: list[RoomOut]  # type: ignore[assignment]


class SaveDraftRequest(ApiModel):
    content: HotelContentIn
    # The version this edit was based on (leave out for a new hotel).
    version: int | None = None


class VersionRequest(ApiModel):
    version: int


class Draft(ApiModel):
    hotel_id: str
    status: str
    version: int
    live: bool
    content: HotelContentOut
    updated_at: datetime
    reason: str | None = None


class DraftResponse(ApiModel):
    draft: Draft


class SupplierHotel(ApiModel):
    hotel_id: str
    name: str
    city: str
    status: str
    live: bool
    listed: bool


class SupplierHotelsResponse(ApiModel):
    hotels: list[SupplierHotel]


# Rates and availability


class CalendarChange(ApiModel):
    from_: Annotated[date, Field(alias="from")]
    # The night before this date is the last one changed.
    to: date
    # Rupees for one room; leave out to keep. Send resetPrice to go back to normal.
    price: Annotated[int | None, Field(ge=1, le=10_000_000)] = None
    reset_price: bool = False
    # Rooms for sale; leave out to keep. Send resetRooms to go back to the room's total.
    rooms: Annotated[int | None, Field(ge=0, le=1000)] = None
    reset_rooms: bool = False
    closed: bool | None = None


class CalendarNight(ApiModel):
    date: date
    price: int
    rooms: int
    booked: int
    held: int
    closed: bool


class CalendarResponse(ApiModel):
    nights: list[CalendarNight]


# Uploads


class UploadRequest(ApiModel):
    kind: Literal["photo", "panorama", "model"]
    content_type: Annotated[str, Field(max_length=100)]
    size_bytes: Annotated[int, Field(ge=1)]


class UploadTargetOut(ApiModel):
    url: str
    method: str
    headers: dict[str, str]
    expires_at: datetime


class Upload(ApiModel):
    id: str
    kind: str
    status: str
    size_bytes: int | None = None
    width: int | None = None
    height: int | None = None
    reason: str | None = None


class UploadResponse(ApiModel):
    upload: Upload
    target: UploadTargetOut | None = None


# Tours


class TourRequest(ApiModel):
    kind: Literal["panorama", "model"]
    upload_id: Text
    poster_upload_id: Text
    title: Text
    room_id: Annotated[str | None, Field(max_length=100)] = None
    initial_heading: Annotated[float, Field(ge=0, lt=360)] = 0


class SupplierTour(ApiModel):
    id: str
    kind: str
    title: str
    room_id: str | None = None
    status: str
    reason: str | None = None


class SupplierToursResponse(ApiModel):
    tours: list[SupplierTour]


class SupplierTourResponse(ApiModel):
    tour: SupplierTour


# Bookings at the supplier's hotels


class GuestBooking(ApiModel):
    reference: str
    hotel_id: str
    hotel_name: str
    room_name: str
    guest_name: str | None = None
    check_in: date
    check_out: date
    rooms: int
    guests: int
    status: str


class GuestBookingsResponse(ApiModel):
    bookings: list[GuestBooking]
