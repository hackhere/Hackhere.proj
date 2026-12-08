"""Tours in the document store: `tours/{id}`.

A tour is a 360° photo (`panorama`) or a 3D model (`model`) of a hotel or one of its
rooms. Suppliers submit them (M12); a manager approves them (M13). Only approved tours
are shown, and the hotel's `has_360` / `has_3d` flags follow them.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Literal

from app.core.documents import Documents, dump, load
from app.features.hotel_details.catalogue_store import catalogue_changed, hotel_path

TourKind = Literal["panorama", "model"]


class TourStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


@dataclass(frozen=True)
class TourRecord:
    id: str
    hotel_id: str
    kind: TourKind
    title: str
    # A storage path (`tours/...`, `uploads/...`), or `demo/...` for generated samples.
    file: str
    content_type: str
    size_bytes: int
    # A picture shown before the viewer opens: a published path or `demo/...`.
    poster: str
    status: TourStatus
    created_at: datetime
    room_id: str | None = None
    org_id: str | None = None
    # The direction the viewer starts facing, in degrees.
    initial_heading: float = 0.0
    # A made-up example, not this hotel's real room. The app must say so.
    sample: bool = False
    version: int = 1
    submitted_by: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    reason: str | None = None


def tour_path(tour_id: str) -> str:
    return f"tours/{tour_id}"


async def get_tour(docs: Documents, tour_id: str) -> TourRecord | None:
    data = await docs.get(tour_path(tour_id))
    return load(TourRecord, data) if data else None


async def save_tour(docs: Documents, tour: TourRecord) -> None:
    await docs.set(tour_path(tour.id), dump(tour))


async def tours_for_hotel(docs: Documents, hotel_id: str) -> list[TourRecord]:
    found = await docs.query("tours", where=[("hotel_id", "==", hotel_id)])
    return sorted((load(TourRecord, d.data) for d in found), key=lambda t: (t.created_at, t.id))


async def tours_in_status(docs: Documents, status: TourStatus) -> list[TourRecord]:
    found = await docs.query("tours", where=[("status", "==", status.value)])
    return [load(TourRecord, d.data) for d in found]


async def refresh_tour_flags(docs: Documents, hotel_id: str) -> None:
    """Sets the hotel's `has_360` and `has_3d` from its approved tours."""
    approved = [t for t in await tours_for_hotel(docs, hotel_id) if t.status is TourStatus.APPROVED]
    if await docs.get(hotel_path(hotel_id)) is None:
        return
    await docs.merge(
        hotel_path(hotel_id),
        {
            "has_360": any(t.kind == "panorama" for t in approved),
            "has_3d": any(t.kind == "model" for t in approved),
        },
    )
    catalogue_changed(docs)
