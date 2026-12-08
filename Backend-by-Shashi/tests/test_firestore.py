"""Firestore: the wishlist and notification stores, the catalogue, and the API with
everything in Firestore, against the local emulator.

Skipped unless FIRESTORE_EMULATOR_HOST is set. To run them:

    firebase emulators:start --only firestore,auth --project demo-travel-verse
    FIRESTORE_EMULATOR_HOST=127.0.0.1:8081 uv run pytest tests/test_firestore.py

The store tests run against the memory stores too, so both behave the same.
"""

from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from google.cloud.firestore import AsyncClient

from app.core.documents import Documents
from app.deps import get_documents, get_notification_store, get_wishlist_store
from app.features.hotel_details.catalogue_store import (
    CatalogueCache,
    read_catalogue,
    read_hotel,
    write_hotels,
)
from app.features.hotel_details.repository import InMemoryCatalogue, load_catalogue
from app.features.notifications.repository import MemoryNotifications
from app.features.notifications.schemas import NotificationKind
from app.features.user_profile.repository import MemoryWishlist
from app.integrations.firebase.documents import FirestoreDocuments
from app.integrations.firebase.firestore import FirestoreNotifications, FirestoreWishlist
from app.main import app
from tests.conftest import (
    BASE_URL,
    FIRESTORE_EMULATOR,
    TEST_PROJECT,
    catalogue_hotels,
    clear_firestore_emulator,
    make_catalogue,
)


@pytest.fixture
async def db() -> AsyncIterator[AsyncClient]:
    """An empty emulator database for one test."""
    if not FIRESTORE_EMULATOR:
        pytest.skip("FIRESTORE_EMULATOR_HOST isn't set")
    clear_firestore_emulator()
    yield AsyncClient(project=TEST_PROJECT)


class Clock:
    """Hands out times one minute apart, so "newest first" is well defined."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        self.now += timedelta(minutes=1)
        return self.now


Stores = tuple[Any, Any]


@pytest.fixture(params=["memory", "firestore"])
def make(request: pytest.FixtureRequest) -> Callable[[], Stores]:
    """Builds the wishlist and notification stores of one kind."""
    if request.param == "memory":
        return lambda: (MemoryWishlist(), MemoryNotifications(Clock()))
    if not FIRESTORE_EMULATOR:
        pytest.skip("FIRESTORE_EMULATOR_HOST isn't set")
    clear_firestore_emulator()

    def firestore() -> Stores:
        # Made inside the test, on the test's own event loop.
        client = AsyncClient(project=TEST_PROJECT)
        return FirestoreWishlist(client, Clock()), FirestoreNotifications(client, Clock())

    return firestore


# Stores: the same behaviour in memory and in Firestore


async def test_wishlist(make: Callable[[], Stores]) -> None:
    wishlist, _ = make()
    for hotel_id in ("h1", "h2", "h1"):
        await wishlist.save("u1", hotel_id)
    assert await wishlist.saved("u1") == ["h2", "h1"]  # most recent first, h1 kept once
    assert await wishlist.has("u1", "h1") and not await wishlist.has("u2", "h1")
    await wishlist.remove("u1", "h1")
    await wishlist.remove("u1", "h1")  # twice is fine
    assert await wishlist.saved("u1") == ["h2"]
    await wishlist.save("u2", "h1")
    await wishlist.forget_user("u1")
    assert await wishlist.saved("u1") == []
    assert await wishlist.saved("u2") == ["h1"]


async def test_notifications(make: Callable[[], Stores]) -> None:
    _, notes = make()
    first = await notes.add("u1", NotificationKind.ACCOUNT, "Welcome", "Hi.")
    second = await notes.add("u1", NotificationKind.BOOKING, "Booked", "Cliff Resort.")
    await notes.add("u2", NotificationKind.GENERAL, "Other", "Not yours.")

    listed = await notes.list_for("u1")
    assert [n.id for n in listed] == [second.id, first.id]
    assert listed[0].kind is NotificationKind.BOOKING
    assert listed[0].created_at.tzinfo is not None

    assert await notes.mark_read("u1", first.id) is True
    assert await notes.mark_read("u2", first.id) is False  # not theirs
    assert await notes.mark_read("u1", "ntf_nope") is False
    assert [n.read for n in await notes.list_for("u1")] == [False, True]
    await notes.mark_all_read("u1")
    assert all(n.read for n in await notes.list_for("u1"))
    assert not (await notes.list_for("u2"))[0].read

    await notes.forget_user("u1")
    assert await notes.list_for("u1") == []
    assert len(await notes.list_for("u2")) == 1


# The catalogue, in either store


async def test_demo_catalogue_round_trip(any_documents: Documents) -> None:
    demo = load_catalogue()
    written = await write_hotels(any_documents, demo.list_hotels())
    # Read back with "today" long ago, so every special night comes back.
    first = await read_catalogue(any_documents, date(2000, 1, 1))
    assert by_id(first) == by_id(demo)

    # Loading again writes the same documents and gives the same catalogue.
    assert await write_hotels(any_documents, demo.list_hotels()) == written
    assert by_id(await read_catalogue(any_documents, date(2000, 1, 1))) == by_id(demo)


def by_id(catalogue: InMemoryCatalogue) -> list[Any]:
    # Firestore returns hotels in ID order; nothing depends on the order.
    return sorted(catalogue.list_hotels(), key=lambda h: h.id)


async def test_past_nights_are_not_read(any_documents: Documents) -> None:
    await write_hotels(any_documents, catalogue_hotels())  # the villa is booked on 9 Dec
    before = await read_catalogue(any_documents, date(2026, 12, 9))
    after = await read_catalogue(any_documents, date(2026, 12, 10))

    def villa(c: InMemoryCatalogue) -> Any:
        cliff = c.get_hotel("htl_cliff")
        assert cliff is not None
        return next(r for r in cliff.rooms if r.id == "rm_cliff_villa")

    assert villa(before).booked == {date(2026, 12, 9): 1}
    assert villa(after).booked == {}
    # Unpublished hotels are stored, still hidden from the catalogue, and readable
    # one at a time (for their supplier and reviewers).
    assert before.get_hotel("htl_hidden") is None
    hidden = await read_hotel(any_documents, "htl_hidden", date(2026, 12, 9))
    assert hidden is not None and not hidden.published


async def test_api_on_firestore(db: AsyncClient, client: TestClient) -> None:
    """The endpoints with everything in Firestore. `client` sets up memory accounts and
    limits; requests go through an async client so they share the test's event loop."""
    docs = FirestoreDocuments(db)
    await write_hotels(docs, make_catalogue().list_hotels())
    wishlist, notes = FirestoreWishlist(db), FirestoreNotifications(db)

    async def from_firestore() -> Documents:
        return docs

    app.dependency_overrides[get_documents] = from_firestore
    app.dependency_overrides[get_wishlist_store] = lambda: wishlist
    app.dependency_overrides[get_notification_store] = lambda: notes

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as api:
        search = await api.get(
            "/api/v1/hotels/search",
            params={
                "destination": "Goa",
                "checkIn": "2026-12-09",
                "checkOut": "2026-12-10",
                "rooms": 1,
                "guests": 2,
            },
        )
        # The villa is booked on the 9th, but the cliff's double room is free.
        assert search.status_code == 200, search.text
        assert [h["id"] for h in search.json()["hotels"]] == ["htl_cliff", "htl_hut"]

        signed_up = (
            await api.post(
                "/api/v1/auth/signup",
                json={
                    "fullName": "Asha",
                    "email": "asha@example.com",
                    "phone": "9876543210",
                    "password": "travel2026",
                },
            )
        ).json()
        me = {"Authorization": f"Bearer {signed_up['accessToken']}"}
        assert (await api.put("/api/v1/wishlist/htl_hut", headers=me)).status_code == 204
        saved = (await api.get("/api/v1/wishlist", headers=me)).json()["hotels"]
        assert [h["id"] for h in saved] == ["htl_hut"]
        [welcome] = (await api.get("/api/v1/notifications", headers=me)).json()["notifications"]
        assert welcome["kind"] == "account"
        assert (await api.delete("/api/v1/me", headers=me)).status_code == 204

    uid = signed_up["user"]["id"]
    assert await wishlist.saved(uid) == [] and await notes.list_for(uid) == []


# The cache in front of the store (no emulator needed)


async def test_cache_refreshes_and_survives_failures() -> None:
    now = [0.0]
    loads: list[date] = []
    fail = [False]
    today = date(2026, 12, 7)

    async def load(day: date) -> Any:
        if fail[0]:
            raise RuntimeError("Firestore down")
        loads.append(day)
        return make_catalogue()

    cache = CatalogueCache(load, refresh_seconds=60, clock=lambda: now[0])
    first = await cache.get(today)
    assert await cache.get(today) is first and len(loads) == 1  # fresh: no new read

    now[0] = 61
    second = await cache.get(today)
    assert second is not first and len(loads) == 2

    cache.invalidate()  # this server changed something
    third = await cache.get(today)
    assert third is not second and len(loads) == 3

    await cache.get(date(2026, 12, 8))  # a new day reads again
    assert loads[-1] == date(2026, 12, 8)

    fail[0] = True
    now[0] = 200
    assert await cache.get(date(2026, 12, 8)) is not None  # the last good copy serves


async def test_cache_without_a_copy_raises() -> None:
    async def load(day: date) -> Any:
        raise RuntimeError("Firestore down")

    with pytest.raises(RuntimeError):
        await CatalogueCache(load).get(date(2026, 12, 7))
