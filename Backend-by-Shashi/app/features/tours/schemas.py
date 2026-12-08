"""Tours (v0.5 proposal, section 3)."""

from datetime import datetime
from enum import StrEnum

from app.schemas.common import ApiModel


class TourKind(StrEnum):
    PANORAMA = "panorama"
    MODEL = "model"


class TourCard(ApiModel):
    id: str
    kind: TourKind
    title: str
    room_id: str | None = None
    poster_url: str
    # A made-up example, not this hotel's own room: label it as a sample.
    sample: bool


class ToursResponse(ApiModel):
    tours: list[TourCard]


class TourFile(ApiModel):
    url: str
    # image/jpeg or image/png for panoramas (equirectangular, 2:1); model/gltf-binary.
    format: str
    size_bytes: int
    # The link stops working then; fetch the tour again for a new one.
    expires_at: datetime | None = None


class Viewer(ApiModel):
    # Degrees: the direction the viewer starts facing.
    initial_heading: float


class Tour(TourCard):
    hotel_id: str
    file: TourFile
    viewer: Viewer


class TourResponse(ApiModel):
    tour: Tour
