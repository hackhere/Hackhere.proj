"""Offer cards (API contract section 3.2)."""

from app.schemas.common import ApiModel


class Offer(ApiModel):
    code: str
    benefit: str
    title: str
    terms: str
    image_url: str


class OffersResponse(ApiModel):
    offers: list[Offer]
