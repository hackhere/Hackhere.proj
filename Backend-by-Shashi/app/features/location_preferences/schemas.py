"""Destination suggestions (API contract section 3.1)."""

from app.schemas.common import ApiModel


class DestinationsResponse(ApiModel):
    destinations: list[str]
