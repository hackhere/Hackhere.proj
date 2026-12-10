"""My bookings, wishlist and notifications: contract section 6a. Each user sees only
their own data."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from app.deps import get_notification_store
from app.features.notifications.repository import MemoryNotifications
from app.features.notifications.schemas import NotificationKind
from app.features.room_booking.repository import BookingState, save_booking
from app.main import app
from tests.conftest import BASE_URL, make_booking


def sign_up(client: TestClient, email: str = "asha@example.com", phone: str = "9876543210") -> Any:
    response = client.post(
        "/api/v1/auth/signup",
        json={"fullName": "Asha", "email": email, "phone": phone, "password": "travel2026"},
    )
    body = response.json()
    return body["user"]["id"], {"Authorization": f"Bearer {body['accessToken']}"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/bookings"),
        ("GET", "/api/v1/wishlist"),
        ("PUT", "/api/v1/wishlist/htl_cliff"),
        ("DELETE", "/api/v1/wishlist/htl_cliff"),
        ("GET", "/api/v1/notifications"),
        ("POST", "/api/v1/notifications/ntf_1/read"),
        ("POST", "/api/v1/notifications/read-all"),
    ],
)
def test_every_endpoint_needs_a_login(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# Wishlist


def test_save_list_and_remove(client: TestClient) -> None:
    _, me = sign_up(client)
    assert client.get("/api/v1/wishlist", headers=me).json() == {"hotels": []}

    for hotel_id in ("htl_cliff", "htl_brick", "htl_cliff"):  # the second cliff is harmless
        response = client.put(f"/api/v1/wishlist/{hotel_id}", headers=me)
        assert response.status_code == 204
        assert response.content == b""

    hotels = client.get("/api/v1/wishlist", headers=me).json()["hotels"]
    assert [h["id"] for h in hotels] == ["htl_brick", "htl_cliff"]  # most recent first
    assert hotels[1] == {
        "id": "htl_cliff",
        "name": "Cliff Resort",
        "area": "Vagator",
        "city": "Goa",
        "rating": 4.8,
        "reviewCount": 2000,
        "pricePerNight": 10000,  # the usual price
        "amenities": ["wifi", "pool", "beachAccess"],
        "imageUrl": f"{BASE_URL}/media/demo/htl_cliff-1.png",
        "location": {"latitude": 15.0, "longitude": 74.0},
    }

    for _ in range(2):  # removing twice is harmless
        assert client.delete("/api/v1/wishlist/htl_cliff", headers=me).status_code == 204
    assert [h["id"] for h in client.get("/api/v1/wishlist", headers=me).json()["hotels"]] == [
        "htl_brick"
    ]


@pytest.mark.parametrize("hotel_id", ["htl_nope", "htl_hidden"])
def test_unknown_hotel_is_404(client: TestClient, hotel_id: str) -> None:
    _, me = sign_up(client)
    for method in ("PUT", "DELETE"):
        response = client.request(method, f"/api/v1/wishlist/{hotel_id}", headers=me)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"


def test_each_user_has_their_own_wishlist(client: TestClient) -> None:
    _, asha = sign_up(client)
    _, ravi = sign_up(client, "ravi@example.com", "9000000000")
    client.put("/api/v1/wishlist/htl_cliff", headers=asha)
    assert client.get("/api/v1/wishlist", headers=ravi).json() == {"hotels": []}


# Notifications


def test_welcome_notification_and_reading(client: TestClient) -> None:
    uid, me = sign_up(client)
    [welcome] = client.get("/api/v1/notifications", headers=me).json()["notifications"]
    assert welcome["kind"] == "account"
    assert welcome["title"] == "Welcome to Travel Verse"
    assert welcome["read"] is False
    assert datetime.fromisoformat(welcome["createdAt"]).tzinfo is not None

    response = client.post(f"/api/v1/notifications/{welcome['id']}/read", headers=me)
    assert response.status_code == 204
    [welcome] = client.get("/api/v1/notifications", headers=me).json()["notifications"]
    assert welcome["read"] is True


async def test_newest_first_and_read_all(client: TestClient) -> None:
    times = iter(datetime(2026, 12, d, 9, 30, tzinfo=UTC) for d in (1, 5, 3))
    store = MemoryNotifications(clock=lambda: next(times))
    app.dependency_overrides[get_notification_store] = lambda: store
    uid, me = sign_up(client)  # welcome, 1 Dec
    await store.add(uid, NotificationKind.BOOKING, "Booking confirmed", "Cliff Resort.")  # 5 Dec
    await store.add(uid, NotificationKind.OFFER, "New offer", "20% off.")  # 3 Dec

    listed = client.get("/api/v1/notifications", headers=me).json()["notifications"]
    assert [n["title"] for n in listed] == [
        "Booking confirmed",
        "New offer",
        "Welcome to Travel Verse",
    ]
    assert listed[0]["createdAt"] == "2026-12-05T09:30:00Z"

    assert client.post("/api/v1/notifications/read-all", headers=me).status_code == 204
    listed = client.get("/api/v1/notifications", headers=me).json()["notifications"]
    assert all(n["read"] for n in listed)


def test_another_users_notification_is_404(client: TestClient) -> None:
    _, asha = sign_up(client)
    _, ravi = sign_up(client, "ravi@example.com", "9000000000")
    [hers] = client.get("/api/v1/notifications", headers=asha).json()["notifications"]
    response = client.post(f"/api/v1/notifications/{hers['id']}/read", headers=ravi)
    assert response.status_code == 404
    assert client.post("/api/v1/notifications/ntf_nope/read", headers=asha).status_code == 404


# Deleting the account


def test_deleting_the_account_removes_its_data(client: TestClient) -> None:
    _, me = sign_up(client)
    client.put("/api/v1/wishlist/htl_cliff", headers=me)
    assert client.delete("/api/v1/me", headers=me).status_code == 204

    _, again = sign_up(client)  # same email and phone, a new account
    assert client.get("/api/v1/wishlist", headers=again).json() == {"hotels": []}
    notifications = client.get("/api/v1/notifications", headers=again).json()["notifications"]
    assert [n["title"] for n in notifications] == ["Welcome to Travel Verse"]


# My bookings


def test_no_bookings_is_an_empty_list(client: TestClient) -> None:
    _, me = sign_up(client)
    response = client.get("/api/v1/bookings", headers=me)
    assert (response.status_code, response.json()) == (200, {"bookings": []})


async def test_my_bookings(client: TestClient, docs: MemoryDocuments) -> None:
    uid, me = sign_up(client)
    other, _ = sign_up(client, "ravi@example.com", "9000000000")
    # Today in the tests is Monday 7 December 2026.
    for record in [
        make_booking(uid, "b1", date(2026, 11, 1), date(2026, 11, 3)),
        make_booking(uid, "b2", date(2026, 12, 20), date(2026, 12, 23)),
        make_booking(uid, "b3", date(2026, 12, 5), date(2026, 12, 7)),  # ends today
        make_booking(uid, "b4", date(2027, 1, 2), date(2027, 1, 4), state=BookingState.CANCELLED),
        make_booking(uid, "b5", date(2027, 2, 1), date(2027, 2, 2), state=BookingState.EXPIRED),
        make_booking(
            uid, "b6", date(2027, 2, 1), date(2027, 2, 2), state=BookingState.PENDING_PAYMENT
        ),
        make_booking(other, "b7", date(2026, 12, 25), date(2026, 12, 26)),
    ]:
        await save_booking(docs, record)

    listed = client.get("/api/v1/bookings", headers=me).json()["bookings"]
    assert [(b["id"], b["status"]) for b in listed] == [
        ("b4", "cancelled"),
        ("b2", "upcoming"),
        ("b3", "completed"),
        ("b1", "completed"),
    ]
    assert listed[1] == {
        "id": "b2",
        "reference": "TV-B2",
        "hotel": {
            "id": "htl_gone",  # no longer in the catalogue, still shown as booked
            "name": "Old Name Hotel",
            "area": "Vagator",
            "city": "Goa",
            "imageUrl": f"{BASE_URL}/media/demo/htl_gone-1.png",
        },
        "checkIn": "2026-12-20",
        "checkOut": "2026-12-23",
        "rooms": 1,
        "guests": 2,
        "totalPrice": 34501,  # paise rounded half up to rupees
        "status": "upcoming",
    }
