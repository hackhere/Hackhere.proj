"""M7: GET /v1/hotels/{id} (contract v0.4 proposal, section 1)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.schemas.common import Hotel
from tests.conftest import BASE_URL, stay

TUE, WED, THU = "2026-12-08", "2026-12-09", "2026-12-10"


def details(client: TestClient, hotel_id: str = "htl_cliff", **params: Any) -> dict[str, Any]:
    response = client.get(f"/api/v1/hotels/{hotel_id}", params=params)
    assert response.status_code == 200, response.text
    hotel: dict[str, Any] = response.json()["hotel"]
    return hotel


def test_without_dates_shows_usual_prices_and_no_availability(client: TestClient) -> None:
    hotel = details(client)
    assert hotel["pricePerNight"] == 10000
    assert [room["id"] for room in hotel["rooms"]] == ["rm_cliff_double", "rm_cliff_villa"]
    assert all("availability" not in room for room in hotel["rooms"])


def test_full_response_shape(client: TestClient) -> None:
    hotel = details(client, **stay(TUE, WED))
    # The top of the response is a contract Hotel, readable by the app's Hotel model.
    Hotel.model_validate(hotel)
    assert hotel["address"] == "1 Test Road"
    assert hotel["location"] == {"latitude": 15.0, "longitude": 74.0}
    assert hotel["description"] == "A test hotel."
    assert hotel["photos"] == [{"imageUrl": f"{BASE_URL}/media/demo/htl_cliff-1.png"}]
    assert hotel["checkInTime"] == "14:00"
    assert hotel["checkOutTime"] == "11:00"
    assert hotel["policies"] == ["Government photo ID required at check-in."]
    assert hotel["rooms"][0] == {
        "id": "rm_cliff_double",
        "name": "Sea Double",
        "description": "Balcony facing the sea.",
        "maxGuests": 2,
        "beds": "1 king bed",
        "photos": [],
        "pricePerNight": 10000,
        "availability": "available",
        "refundable": True,
        "cancellationPolicy": (
            "Free cancellation until 48 hours before check-in. "
            "After that, one night's price is charged."
        ),
    }


def test_availability_for_a_stay(client: TestClient) -> None:
    rooms = details(client, **stay(TUE, THU))["rooms"]
    # Available rooms first; the villa is booked on Wednesday.
    assert [(r["id"], r["availability"]) for r in rooms] == [
        ("rm_cliff_double", "available"),
        ("rm_cliff_villa", "soldOut"),
    ]


def test_rooms_too_small_for_the_guests(client: TestClient) -> None:
    rooms = details(client, **stay(THU, "2026-12-11", guests=3))["rooms"]
    assert {r["id"]: r["availability"] for r in rooms} == {
        "rm_cliff_double": "tooSmall",
        "rm_cliff_villa": "available",
    }


def test_price_matches_search_for_the_same_stay(client: TestClient) -> None:
    for check_in, check_out in [(TUE, THU), (THU, "2026-12-12")]:
        params = stay(check_in, check_out)
        found = client.get(
            "/api/v1/hotels/search", params={**params, "destination": "cliff"}
        ).json()["hotels"]
        assert details(client, **params)["pricePerNight"] == found[0]["pricePerNight"]


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"checkIn": TUE}, "checkOut"),
        ({"guests": 2}, "checkIn"),
        ({"checkIn": TUE, "checkOut": WED, "rooms": 1}, "guests"),
        (stay("2026-12-01", WED), "checkIn"),
        (stay(WED, TUE), "checkOut"),
        (stay(TUE, WED, rooms=2, guests=1), "guests"),
        (stay(TUE, WED, rooms=9, guests=9), "rooms"),
    ],
)
def test_invalid_parameters(client: TestClient, params: dict[str, Any], field: str) -> None:
    response = client.get("/api/v1/hotels/htl_cliff", params=params)
    assert response.status_code == 400
    assert response.json()["error"]["field"] == field


@pytest.mark.parametrize("hotel_id", ["htl_missing", "htl_hidden"])
def test_unknown_or_unlisted_hotel_is_404(client: TestClient, hotel_id: str) -> None:
    response = client.get(f"/api/v1/hotels/{hotel_id}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
