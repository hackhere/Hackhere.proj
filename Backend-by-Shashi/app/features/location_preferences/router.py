"""GET /destinations (API contract section 3.1)."""

from fastapi import APIRouter, Response

from app.deps import Catalogue
from app.features.location_preferences.schemas import DestinationsResponse
from app.features.location_preferences.service import destinations

router = APIRouter()


@router.get(
    "/destinations",
    response_model=DestinationsResponse,
    summary="List the cities the homepage suggests",
)
def list_destinations(catalogue: Catalogue, response: Response) -> DestinationsResponse:
    response.headers["Cache-Control"] = "public, max-age=300"
    return DestinationsResponse(destinations=destinations(catalogue))
