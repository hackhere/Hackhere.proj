"""Tours of a hotel, and one tour's file when its viewer opens."""

from datetime import timedelta

from fastapi import APIRouter

from app.core.errors import not_found
from app.deps import Catalogue, Files, Now, Store
from app.features.hotel_details.repository import PhotoRecord
from app.features.hotel_details.service import CatalogueService
from app.features.tours.repository import TourRecord, TourStatus, get_tour, tours_for_hotel
from app.features.tours.schemas import (
    Tour,
    TourCard,
    TourFile,
    TourKind,
    TourResponse,
    ToursResponse,
    Viewer,
)
from app.schemas.common import ErrorResponse

router = APIRouter()

LINK_MINUTES = 15


def to_card(tour: TourRecord, catalogue: CatalogueService) -> TourCard:
    return TourCard(
        id=tour.id,
        kind=TourKind(tour.kind),
        title=tour.title,
        room_id=tour.room_id,
        poster_url=catalogue.image_url(PhotoRecord(tour.poster)),
        sample=tour.sample,
    )


@router.get(
    "/hotels/{hotel_id}/tours",
    response_model=ToursResponse,
    response_model_exclude_none=True,
    responses={404: {"model": ErrorResponse}},
    summary="List a hotel's tours",
)
async def list_tours(hotel_id: str, docs: Store, catalogue: Catalogue) -> ToursResponse:
    """Approved 360° photos and 3D models, without their files (fetch one tour when its
    viewer opens). Tours marked `sample` are examples, not the hotel's own rooms."""
    catalogue.get_hotel(hotel_id)  # 404 for a hotel that isn't listed
    tours = await tours_for_hotel(docs, hotel_id)
    approved = [t for t in tours if t.status is TourStatus.APPROVED]
    return ToursResponse(tours=[to_card(t, catalogue) for t in approved])


@router.get(
    "/tours/{tour_id}",
    response_model=TourResponse,
    response_model_exclude_none=True,
    responses={404: {"model": ErrorResponse}},
    summary="Get one tour with its file",
)
async def get_one_tour(
    tour_id: str, docs: Store, catalogue: Catalogue, files: Files, now: Now
) -> TourResponse:
    tour = await get_tour(docs, tour_id)
    if (
        tour is None
        or tour.status is not TourStatus.APPROVED
        or catalogue.repository.get_hotel(tour.hotel_id) is None
    ):
        raise not_found("No such tour.")
    if tour.file.startswith("demo/"):
        url, expires = catalogue.image_url(PhotoRecord(tour.file)), None
    else:
        expires = now + timedelta(minutes=LINK_MINUTES)
        url = catalogue.image_url(PhotoRecord(await files.private_link(tour.file, expires)))
    card = to_card(tour, catalogue)
    return TourResponse(
        tour=Tour(
            **card.model_dump(by_alias=False),
            hotel_id=tour.hotel_id,
            file=TourFile(
                url=url, format=tour.content_type, size_bytes=tour.size_bytes, expires_at=expires
            ),
            viewer=Viewer(initial_heading=tour.initial_heading),
        )
    )
