"""Supplier records in the document store.

- `supplierApplications/{id}`: a request to become a supplier, decided by a manager
- `hotelDrafts/{hotelId}`: a supplier's working copy of a hotel and its room types.
  The live hotel (`hotels/{id}`) changes only when a reviewer approves the draft, so
  the last approved version stays live meanwhile.
- `uploads/{id}`: a file a supplier uploaded, checked before it can be used

Photos in a draft are either published links or `upload:{uploadId}` until approved.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.core.documents import Documents, dump, load
from app.core.media import Kind
from app.features.hotel_details.repository import PhotoRecord, RoomUnit
from app.schemas.common import Amenity

UPLOAD_PREFIX = "upload:"


class ReviewStatus(StrEnum):
    DRAFT = "draft"
    PENDING = "pending"  # waiting for a reviewer
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class ApplicationRecord:
    id: str
    uid: str
    business_name: str
    contact_name: str
    contact_phone: str
    address: str
    region_ids: tuple[str, ...]
    created_at: datetime
    status: ReviewStatus = ReviewStatus.PENDING
    version: int = 1
    email: str | None = None
    gstin: str | None = None
    note: str | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None
    reason: str | None = None
    org_id: str | None = None


@dataclass(frozen=True)
class RoomContent:
    id: str
    name: str
    max_guests: int
    beds: str
    total_rooms: int
    base_price_paise: int
    refundable: bool
    description: str | None = None
    weekend_price_paise: int | None = None
    free_cancellation_hours: int = 24
    late_cancellation_nights: int = 1
    photos: tuple[PhotoRecord, ...] = ()
    units: tuple[RoomUnit, ...] = ()


@dataclass(frozen=True)
class HotelContent:
    name: str
    area: str
    city: str
    address: str
    latitude: float
    longitude: float
    description: str
    amenities: tuple[Amenity, ...]
    photos: tuple[PhotoRecord, ...]
    check_in_time: str
    check_out_time: str
    policies: tuple[str, ...]
    rooms: tuple[RoomContent, ...]
    floors: int | None = None


@dataclass(frozen=True)
class DraftRecord:
    hotel_id: str
    org_id: str
    content: HotelContent
    status: ReviewStatus
    version: int
    updated_at: datetime
    updated_by: str
    # Whether an approved version is live.
    live: bool = False
    submitted_by: str | None = None
    submitted_at: datetime | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    reason: str | None = None


class UploadStatus(StrEnum):
    WAITING = "waiting"  # for the file
    READY = "ready"
    REJECTED = "rejected"


@dataclass(frozen=True)
class UploadRecord:
    id: str
    org_id: str
    uid: str
    kind: Kind
    path: str
    content_type: str
    max_bytes: int
    created_at: datetime
    expires_at: datetime
    status: UploadStatus = UploadStatus.WAITING
    size_bytes: int | None = None
    width: int | None = None
    height: int | None = None
    reason: str | None = None


def application_path(application_id: str) -> str:
    return f"supplierApplications/{application_id}"


def draft_path(hotel_id: str) -> str:
    return f"hotelDrafts/{hotel_id}"


def upload_path(upload_id: str) -> str:
    return f"uploads/{upload_id}"


async def get_application(docs: Documents, application_id: str) -> ApplicationRecord | None:
    data = await docs.get(application_path(application_id))
    return load(ApplicationRecord, data) if data else None


async def applications_by(docs: Documents, uid: str) -> list[ApplicationRecord]:
    found = await docs.query("supplierApplications", where=[("uid", "==", uid)])
    return sorted((load(ApplicationRecord, d.data) for d in found), key=lambda a: a.created_at)


async def applications_in(docs: Documents, status: ReviewStatus) -> list[ApplicationRecord]:
    found = await docs.query("supplierApplications", where=[("status", "==", status.value)])
    return [load(ApplicationRecord, d.data) for d in found]


async def get_draft(docs: Documents, hotel_id: str) -> DraftRecord | None:
    data = await docs.get(draft_path(hotel_id))
    return load(DraftRecord, data) if data else None


async def save_draft(docs: Documents, draft: DraftRecord) -> None:
    await docs.set(draft_path(draft.hotel_id), dump(draft))


async def drafts_of(docs: Documents, org_id: str) -> list[DraftRecord]:
    found = await docs.query("hotelDrafts", where=[("org_id", "==", org_id)])
    return [load(DraftRecord, d.data) for d in found]


async def drafts_in(docs: Documents, status: ReviewStatus) -> list[DraftRecord]:
    found = await docs.query("hotelDrafts", where=[("status", "==", status.value)])
    return [load(DraftRecord, d.data) for d in found]


async def get_upload(docs: Documents, upload_id: str) -> UploadRecord | None:
    data = await docs.get(upload_path(upload_id))
    return load(UploadRecord, data) if data else None


async def save_upload(docs: Documents, upload: UploadRecord) -> None:
    await docs.set(upload_path(upload.id), dump(upload))
