"""M1: GET /v1/destinations and GET /v1/offers (contract section 3)."""

from fastapi.testclient import TestClient

from tests.conftest import stay


def test_destinations_are_listed_cities_alphabetically(client: TestClient) -> None:
    response = client.get("/api/v1/destinations")
    assert response.status_code == 200
    # Ooty only has an unpublished hotel, so it isn't suggested.
    assert response.json() == {"destinations": ["Bangalore", "Goa"]}
    assert response.headers["cache-control"] == "public, max-age=300"


def test_every_destination_finds_hotels(client: TestClient) -> None:
    for city in client.get("/api/v1/destinations").json()["destinations"]:
        response = client.get(
            "/api/v1/hotels/search", params=stay("2026-12-08", "2026-12-09", destination=city)
        )
        assert response.json()["hotels"], city


def test_offers_are_empty_until_codes_work_at_checkout(client: TestClient) -> None:
    response = client.get("/api/v1/offers")
    assert response.status_code == 200
    assert response.json() == {"offers": []}
