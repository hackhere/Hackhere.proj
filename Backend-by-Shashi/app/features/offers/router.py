"""GET /offers (API contract section 3.2): live offers whose codes work at checkout."""

from fastapi import APIRouter

from app.deps import Catalogue, Store, Today
from app.features.offers.repository import active_offers
from app.features.offers.schemas import OffersResponse
from app.features.offers.service import live_cards

router = APIRouter()


@router.get("/offers", response_model=OffersResponse, summary="List live offers")
async def list_offers(docs: Store, catalogue: Catalogue, today: Today) -> OffersResponse:
    """Offers running today, ending soonest first. An empty list hides the section."""
    return OffersResponse(offers=live_cards(await active_offers(docs), today, catalogue))
