"""A small, fixed catalogue and a fixed "today", so every rule is tested with known numbers."""

import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.documents import Documents, MemoryDocuments
from app.core.rate_limit import Limit, RateLimiter
from app.core.security import get_identity
from app.deps import (
    get_chat_limiter,
    get_chat_model,
    get_documents,
    get_file_storage,
    get_gateway,
    get_notification_store,
    get_now,
    get_today,
    get_wishlist_store,
)
from app.features.authentication.memory import MemoryIdentity
from app.features.authentication.router import get_auth_limits
from app.features.authentication.service import AuthLimits
from app.features.hotel_details.catalogue_store import hotel_documents
from app.features.hotel_details.repository import (
    HotelRecord,
    InMemoryCatalogue,
    PhotoRecord,
    RoomType,
    RoomUnit,
)
from app.features.notifications.repository import MemoryNotifications
from app.features.room_booking.cancellation import Policy
from app.features.room_booking.repository import BookingRecord, BookingState, Price
from app.features.user_profile.repository import MemoryWishlist
from app.integrations.payments.mock import MockGateway
from app.integrations.storage.local import LocalFileStorage
from app.main import app
from app.schemas.common import Amenity

# Tests call the jobs themselves.
settings.run_jobs = False
settings.requests_per_minute = 0  # one test client makes many calls a minute

TODAY = date(2026, 12, 7)  # a Monday
NOW = datetime(2026, 12, 7, 4, 30, tzinfo=UTC)  # 10:00 that day in India
BASE_URL = "http://127.0.0.1:8000"

FIRESTORE_EMULATOR = os.environ.get("FIRESTORE_EMULATOR_HOST")
# Its own project, so tests never touch the data a local server uses.
TEST_PROJECT = "demo-travel-verse-tests"


def clear_firestore_emulator() -> None:
    url = (
        f"http://{FIRESTORE_EMULATOR}/emulator/v1/projects/{TEST_PROJECT}"
        "/databases/(default)/documents"
    )
    httpx.delete(url).raise_for_status()


@pytest.fixture(params=["memory", "firestore"])
async def any_documents(request: pytest.FixtureRequest) -> Documents:
    """An empty document store: in memory, then on the Firestore emulator if it runs."""
    if request.param == "memory":
        return MemoryDocuments()
    if not FIRESTORE_EMULATOR:
        pytest.skip("FIRESTORE_EMULATOR_HOST isn't set")
    from google.cloud.firestore import AsyncClient

    from app.integrations.firebase.documents import FirestoreDocuments

    clear_firestore_emulator()
    return FirestoreDocuments(AsyncClient(project=TEST_PROJECT))


def room(id: str, **fields: Any) -> RoomType:
    defaults: dict[str, Any] = {
        "name": id,
        "max_guests": 2,
        "beds": "1 double bed",
        "total_rooms": 2,
        "base_price_paise": 100_000,
        "refundable": True,
    }
    return RoomType(id=id, **(defaults | fields))


def hotel(id: str, rooms: tuple[RoomType, ...], **fields: Any) -> HotelRecord:
    defaults: dict[str, Any] = {
        "name": id,
        "area": "Area",
        "city": "City",
        "rating": 4.0,
        "review_count": 100,
        "amenities": (),
        "address": "1 Test Road",
        "latitude": 15.0,
        "longitude": 74.0,
        "description": "A test hotel.",
        "photos": (PhotoRecord(f"demo/{id}-1.png"),),
        "check_in_time": "14:00",
        "check_out_time": "11:00",
    }
    return HotelRecord(id=id, rooms=rooms, **(defaults | fields))


def catalogue_hotels() -> list[HotelRecord]:
    cliff = hotel(
        "htl_cliff",
        name="Cliff Resort",
        area="Vagator",
        city="Goa",
        rating=4.8,
        review_count=2000,
        amenities=(Amenity.POOL, Amenity.BEACH_ACCESS, Amenity.WIFI),
        policies=("Government photo ID required at check-in.",),
        floors=2,
        rooms=(
            room(
                "rm_cliff_double",
                name="Sea Double",
                beds="1 king bed",
                base_price_paise=1_000_000,
                weekend_price_paise=1_200_000,
                free_cancellation_hours=48,
                description="Balcony facing the sea.",
                units=(RoomUnit("101", 1), RoomUnit("201", 2)),
            ),
            room(
                "rm_cliff_villa",
                name="Villa",
                max_guests=4,
                total_rooms=1,
                base_price_paise=1_500_000,
                refundable=False,
                booked={date(2026, 12, 9): 1},
            ),
        ),
    )
    hut = hotel(
        "htl_hut",
        name="Sandbar Huts",
        area="Palolem",
        city="Goa",
        latitude=15.0102,
        longitude=74.0230,
        rating=5.0,
        review_count=3,
        amenities=(Amenity.BEACH_ACCESS,),
        rooms=(room("rm_hut", total_rooms=3, base_price_paise=400_000),),
    )
    brick = hotel(
        "htl_brick",
        name="Brick House",
        area="Koramangala",
        city="Bangalore",
        latitude=12.9352,
        longitude=77.6245,
        rating=4.1,
        review_count=500,
        amenities=(Amenity.WIFI, Amenity.PARKING),
        rooms=(
            room(
                "rm_brick",
                max_guests=3,
                total_rooms=5,
                base_price_paise=300_050,
                closed=frozenset({date(2026, 12, 10)}),
            ),
        ),
    )
    hidden = hotel(
        "htl_hidden",
        city="Ooty",
        published=False,
        rooms=(room("rm_hidden", base_price_paise=100_000),),
    )
    return [cliff, hut, brick, hidden]


def make_catalogue() -> InMemoryCatalogue:
    return InMemoryCatalogue(catalogue_hotels())


@pytest.fixture
def identity() -> MemoryIdentity:
    """The account store for one test: starts empty, never touches Firebase."""
    return MemoryIdentity()


class Clock:
    """The time the API sees; tests move it on."""

    def __init__(self) -> None:
        self.now = NOW

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def docs() -> MemoryDocuments:
    """The test's own store, holding the test hotels."""
    store = MemoryDocuments()
    store.put_all(item for h in catalogue_hotels() for item in hotel_documents(h))
    return store


@pytest.fixture
def gateway() -> MockGateway:
    return MockGateway()


@pytest.fixture
def notifications() -> MemoryNotifications:
    return MemoryNotifications()


@pytest.fixture
def files(tmp_path: Path) -> LocalFileStorage:
    return LocalFileStorage(tmp_path / "storage", "test-secret")


@pytest.fixture
def client(
    identity: MemoryIdentity,
    docs: MemoryDocuments,
    clock: Clock,
    gateway: MockGateway,
    notifications: MemoryNotifications,
    files: LocalFileStorage,
) -> Iterator[TestClient]:
    app.dependency_overrides[get_documents] = lambda: docs
    app.dependency_overrides[get_today] = lambda: TODAY
    app.dependency_overrides[get_now] = lambda: clock.now
    app.dependency_overrides[get_gateway] = lambda: gateway
    app.dependency_overrides[get_file_storage] = lambda: files
    # Chat: the offline planner (never the network), and a fresh limit for each test.
    limiter = RateLimiter((Limit(10, 60), Limit(100, 86_400)), "Slow down.")
    app.dependency_overrides[get_chat_model] = lambda: None
    app.dependency_overrides[get_chat_limiter] = lambda: limiter
    # Accounts: in memory, with fresh rate limits for each test.
    auth_limits = AuthLimits.default()
    app.dependency_overrides[get_identity] = lambda: identity
    app.dependency_overrides[get_auth_limits] = lambda: auth_limits
    # Each user's data: empty for each test.
    wishlist = MemoryWishlist()
    app.dependency_overrides[get_wishlist_store] = lambda: wishlist
    app.dependency_overrides[get_notification_store] = lambda: notifications
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def stay(
    check_in: str, check_out: str, rooms: int = 1, guests: int = 2, **extra: Any
) -> dict[str, Any]:
    return {"checkIn": check_in, "checkOut": check_out, "rooms": rooms, "guests": guests, **extra}


def make_booking(
    uid: str, id: str, check_in: date, check_out: date, **fields: Any
) -> BookingRecord:
    """A stored booking for list tests, paid unless `state` says otherwise."""
    total = fields.pop("total_paise", 3_450_050)
    defaults: dict[str, Any] = {
        "reference": f"TV-{id.upper()}",
        "hotel_id": "htl_gone",
        "hotel_name": "Old Name Hotel",
        "hotel_area": "Vagator",
        "hotel_city": "Goa",
        "hotel_image": "demo/htl_gone-1.png",
        "room_id": "rm_gone",
        "room_name": "Gone Room",
        "check_in_time": "14:00",
        "rooms": 1,
        "guests": 2,
        "price": Price((total,), total, 0, 0, total),
        "policy": Policy(refundable=True),
        "state": BookingState.CONFIRMED,
        "created_at": NOW,
        "paid_paise": total,
    }
    return BookingRecord(
        id=id, uid=uid, check_in=check_in, check_out=check_out, **(defaults | fields)
    )


def account(
    client: TestClient, email: str = "asha@example.com", phone: str = "9876543210"
) -> tuple[str, dict[str, str]]:
    """Signs up; returns the user ID and the headers for 🔒 calls."""
    response = client.post(
        "/api/v1/auth/signup",
        json={"fullName": "Asha Raman", "email": email, "phone": phone, "password": "travel2026"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["user"]["id"], {"Authorization": f"Bearer {body['accessToken']}"}
