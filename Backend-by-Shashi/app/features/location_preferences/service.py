"""Destination suggestions for the homepage."""

from app.features.hotel_details.service import CatalogueService


def destinations(catalogue: CatalogueService) -> list[str]:
    """Cities with at least one listed hotel, alphabetically, so every suggestion
    leads to results."""
    return sorted({hotel.city for hotel in catalogue.published_hotels()}, key=str.casefold)
