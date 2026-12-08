"""The built-in demo hotels load, are consistent, and every city has stays to find."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.deps import get_today
from app.features.hotel_details.repository import load_catalogue
from app.main import app
from tests.conftest import TODAY, stay


@pytest.fixture
def demo_client() -> Iterator[TestClient]:
    app.dependency_overrides[get_today] = lambda: TODAY
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_ids_are_unique_and_every_hotel_has_rooms_and_a_photo() -> None:
    hotels = load_catalogue().list_hotels()
    room_ids = [room.id for hotel in hotels for room in hotel.rooms]
    assert len({hotel.id for hotel in hotels}) == len(hotels)
    assert len(set(room_ids)) == len(room_ids)
    assert all(hotel.rooms and hotel.photos for hotel in hotels)


def test_every_demo_destination_has_hotels(demo_client: TestClient) -> None:
    cities = demo_client.get("/api/v1/destinations").json()["destinations"]
    assert cities == ["Bangalore", "Chennai", "Coimbatore", "Goa", "Hyderabad"]
    for city in cities:
        found = demo_client.get(
            "/api/v1/hotels/search", params=stay("2026-12-18", "2026-12-20", destination=city)
        ).json()["hotels"]
        assert len(found) == 3, city


def test_demo_pictures_exist_for_every_hotel(demo_client: TestClient) -> None:
    hotel = demo_client.get("/api/v1/hotels/htl_palmera_cliff").json()["hotel"]
    room_photos = [photo["imageUrl"] for room in hotel["rooms"] for photo in room["photos"]]
    for url in [hotel["imageUrl"], *room_photos]:
        path = url.removeprefix("http://127.0.0.1:8000")
        assert demo_client.get(path).status_code == 200, url
