"""M2: GET /v1/hotels/search (contract section 4)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import BASE_URL, stay

SEARCH = "/api/v1/hotels/search"
TUE, WED, THU, FRI, SAT = "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12"


def ids(client: TestClient, **params: Any) -> list[str]:
    response = client.get(SEARCH, params=params)
    assert response.status_code == 200, response.text
    return [hotel["id"] for hotel in response.json()["hotels"]]


def prices(client: TestClient, **params: Any) -> dict[str, int]:
    hotels = client.get(SEARCH, params=params).json()["hotels"]
    return {hotel["id"]: hotel["pricePerNight"] for hotel in hotels}


def test_result_is_a_contract_hotel(client: TestClient) -> None:
    hotels = client.get(SEARCH, params=stay(TUE, THU, destination="vagator")).json()["hotels"]
    assert hotels == [
        {
            "id": "htl_cliff",
            "name": "Cliff Resort",
            "area": "Vagator",
            "city": "Goa",
            "rating": 4.8,
            "reviewCount": 2000,
            "pricePerNight": 10000,
            # In the app's display order, not the order stored.
            "amenities": ["wifi", "pool", "beachAccess"],
            "imageUrl": f"{BASE_URL}/media/demo/htl_cliff-1.png",
            "location": {"latitude": 15.0, "longitude": 74.0},
            "nearby": None,  # only filled when the search has `near`
        }
    ]


@pytest.mark.parametrize(
    ("destination", "expected"),
    [
        ("goa", {"htl_cliff", "htl_hut"}),  # city, any case
        ("PALOLEM", {"htl_hut"}),  # area
        ("brick", {"htl_brick"}),  # hotel name
        ("  ", {"htl_cliff", "htl_hut", "htl_brick"}),  # blank means anywhere
        ("Atlantis", set()),
    ],
)
def test_destination_matches_city_area_or_name(
    client: TestClient, destination: str, expected: set[str]
) -> None:
    assert set(ids(client, **stay(TUE, WED, destination=destination))) == expected


def test_no_matches_is_an_empty_list(client: TestClient) -> None:
    response = client.get(SEARCH, params=stay(TUE, WED, destination="Atlantis"))
    assert response.status_code == 200
    assert response.json() == {"hotels": [], "near": None}


def test_unpublished_hotels_never_appear(client: TestClient) -> None:
    assert "htl_hidden" not in ids(client, **stay(TUE, WED))


def test_price_is_the_nightly_average_for_one_room(client: TestClient) -> None:
    # Thursday is a weekday (10,000) and Friday a weekend night (12,000).
    assert prices(client, **stay(THU, SAT, destination="cliff"))["htl_cliff"] == 11000


def test_price_rounds_half_up_to_the_rupee(client: TestClient) -> None:
    # 3,000.50 rupees a night.
    assert prices(client, **stay(FRI, SAT, destination="brick"))["htl_brick"] == 3001


def test_room_must_fit_the_guests(client: TestClient) -> None:
    # Three guests in one room: the double is too small, and the villa is
    # fully booked on Wednesday. The hut sleeps two.
    assert ids(client, **stay(TUE, THU, guests=3, destination="goa")) == []
    # Two doubles take three guests.
    assert ids(client, **stay(TUE, THU, rooms=2, guests=3, destination="cliff")) == ["htl_cliff"]


def test_a_fully_booked_night_removes_the_room(client: TestClient) -> None:
    # Only the villa sleeps four, and it's taken on Wednesday.
    assert ids(client, **stay(TUE, THU, guests=4, destination="cliff")) == []
    assert ids(client, **stay(THU, FRI, guests=4, destination="cliff")) == ["htl_cliff"]


def test_a_closed_night_removes_the_hotel(client: TestClient) -> None:
    assert ids(client, **stay(WED, FRI, destination="brick")) == []
    assert ids(client, **stay(FRI, SAT, destination="brick")) == ["htl_brick"]


def test_enough_rooms_must_be_free(client: TestClient) -> None:
    # Cliff has two doubles and one villa; the hut has three huts.
    assert ids(client, **stay(THU, FRI, rooms=3, guests=3, destination="goa")) == ["htl_hut"]


def test_filters(client: TestClient) -> None:
    assert ids(client, **stay(TUE, WED, destination="goa", maxPrice=5000)) == ["htl_hut"]
    assert ids(client, **stay(TUE, WED, destination="goa", minRating=4.9)) == ["htl_hut"]
    assert ids(client, **stay(TUE, WED, amenities="pool,beachAccess")) == ["htl_cliff"]
    assert ids(client, **stay(TUE, WED, amenities="wifi, parking")) == ["htl_brick"]


@pytest.mark.parametrize(
    ("sort", "expected"),
    [
        # 4.8 from 2,000 reviews beats 5.0 from three.
        ("recommended", ["htl_cliff", "htl_brick", "htl_hut"]),
        ("priceLow", ["htl_brick", "htl_hut", "htl_cliff"]),
        ("priceHigh", ["htl_cliff", "htl_hut", "htl_brick"]),
        ("rating", ["htl_hut", "htl_cliff", "htl_brick"]),
    ],
)
def test_sort_orders(client: TestClient, sort: str, expected: list[str]) -> None:
    assert ids(client, **stay(TUE, WED, sort=sort)) == expected


def test_recommended_is_the_default(client: TestClient) -> None:
    assert ids(client, **stay(TUE, WED)) == ids(client, **stay(TUE, WED, sort="recommended"))


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"checkOut": WED, "rooms": 1, "guests": 1}, "checkIn"),
        (stay("2026-12-06", WED), "checkIn"),  # yesterday
        (stay("08-12-2026", WED), "checkIn"),  # not YYYY-MM-DD
        (stay(TUE, TUE), "checkOut"),
        (stay(TUE, "2026-12-07"), "checkOut"),
        (stay(TUE, "2028-01-07"), "checkOut"),  # 396 days from today
        (stay(TUE, WED, rooms=0, guests=1), "rooms"),
        (stay(TUE, WED, rooms=7, guests=7), "rooms"),
        (stay(TUE, WED, guests=13), "guests"),
        (stay(TUE, WED, rooms=3, guests=2), "guests"),
        (stay(TUE, WED, maxPrice=0), "maxPrice"),
        (stay(TUE, WED, maxPrice="cheap"), "maxPrice"),
        (stay(TUE, WED, minRating=5.5), "minRating"),
        (stay(TUE, WED, amenities="pool,sauna"), "amenities"),
        (stay(TUE, WED, sort="price"), "sort"),
    ],
)
def test_invalid_parameters(client: TestClient, params: dict[str, Any], field: str) -> None:
    response = client.get(SEARCH, params=params)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "invalid_request"
    assert error["field"] == field


def test_check_out_on_the_last_allowed_day_is_fine(client: TestClient) -> None:
    # 395 days after 7 December 2026.
    assert client.get(SEARCH, params=stay("2028-01-05", "2028-01-06")).status_code == 200


def test_today_is_a_valid_check_in(client: TestClient) -> None:
    assert client.get(SEARCH, params=stay("2026-12-07", TUE)).status_code == 200


# Preferred location (contract section 6.7). In the test catalogue the cliff resort is
# at 15.0, 74.0, the huts on Palolem beach and the brick house in Koramangala.


def near_search(client: TestClient, **params: Any) -> dict[str, Any]:
    response = client.get(SEARCH, params=stay(TUE, WED, **params))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_near_a_named_place_says_how_far_and_puts_the_closest_first(
    client: TestClient,
) -> None:
    body = near_search(client, near="palolem beach")
    assert body["near"] == "Palolem Beach"
    assert [(h["id"], h["nearby"]) for h in body["hotels"]] == [
        # The huts come first though the resort ranks higher without `near`.
        ("htl_hut", {"name": "Palolem Beach", "distanceKm": 0.2}),
        ("htl_cliff", {"name": "Palolem Beach", "distanceKm": 2.8}),
        ("htl_brick", None),  # Bangalore: never hidden, just last
    ]


def test_near_a_kind_of_place_uses_the_closest_one(client: TestClient) -> None:
    body = near_search(client, near="Near the BEACH, please")
    assert body["near"] == "the beach"
    assert [h["nearby"] and h["nearby"]["name"] for h in body["hotels"]] == [
        "Palolem Beach",
        "Palolem Beach",
        None,
    ]


def test_a_place_too_far_from_every_hotel_changes_nothing(client: TestClient) -> None:
    body = near_search(client, near="goa airport")  # both airports are over 25 km away
    assert body["near"] == "the airport"
    assert [h["nearby"] for h in body["hotels"]] == [None, None, None]
    assert [h["id"] for h in body["hotels"]] == ids(client, **stay(TUE, WED))


@pytest.mark.parametrize("near", ["", "somewhere quiet", "seashells"])
def test_unrecognised_near_is_ignored(client: TestClient, near: str) -> None:
    body = near_search(client, near=near)
    assert body["near"] is None
    assert [h["id"] for h in body["hotels"]] == ids(client, **stay(TUE, WED))


def test_near_keeps_a_chosen_sort(client: TestClient) -> None:
    body = near_search(client, near="palolem", sort="priceHigh")
    found = [h["pricePerNight"] for h in body["hotels"]]
    assert found == sorted(found, reverse=True)
    assert body["hotels"][0]["nearby"] is not None


def test_near_is_at_most_100_characters(client: TestClient) -> None:
    response = client.get(SEARCH, params=stay(TUE, WED, near="x" * 101))
    assert response.status_code == 400
