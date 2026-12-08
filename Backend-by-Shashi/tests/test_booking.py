"""M8: quotes, bookings, holds and cancellation (v0.5 proposal, section 1).

The test hotels (conftest): Cliff Resort's Sea Double (2 rooms, ₹10,000, ₹12,000 on
Friday and Saturday nights, free cancellation until 48 hours before) and its Villa
(1 room, ₹15,000, non-refundable, booked on 9 December); Sandbar Huts (3 rooms,
₹4,000); Brick House (5 rooms, ₹3,000.50, closed on 10 December). Today is Monday
7 December 2026, 10:00 in India.
"""

import asyncio
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.documents import Documents, MemoryDocuments
from app.features.hotel_details.catalogue_store import read_catalogue, write_hotels
from app.features.hotel_details.service import CatalogueService, Stay
from app.features.notifications.repository import MemoryNotifications
from app.features.offers.repository import OfferRecord, get_offer, save_offer, uses_by
from app.features.room_booking import repository as store
from app.features.room_booking.service import BookingService
from app.integrations.payments.mock import MockGateway
from app.workers.jobs import run_jobs
from tests.conftest import NOW, TODAY, Clock, account, catalogue_hotels

QUOTES = "/api/v1/quotes"
BOOKINGS = "/api/v1/bookings"


def quote_body(**changes: Any) -> dict[str, Any]:
    body = {
        "hotelId": "htl_cliff",
        "roomId": "rm_cliff_double",
        "checkIn": "2026-12-11",  # Friday
        "checkOut": "2026-12-13",
        "rooms": 2,
        "guests": 3,
    }
    return body | changes


def quote(client: TestClient, me: dict[str, str], **changes: Any) -> Any:
    response = client.post(QUOTES, json=quote_body(**changes), headers=me)
    assert response.status_code == 201, response.text
    return response.json()["quote"]


def book(client: TestClient, me: dict[str, str], quote_id: str, key: str = "key-1") -> Any:
    return client.post(BOOKINGS, json={"quoteId": quote_id}, headers=me | {"Idempotency-Key": key})


def error(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


# Quotes


def test_quote_prices_every_night_on_the_server(client: TestClient) -> None:
    _, me = account(client)
    q = quote(client, me)
    assert q["nights"] == [
        {"date": "2026-12-11", "price": 12000},
        {"date": "2026-12-12", "price": 12000},
    ]
    assert (q["subtotal"], q["discount"], q["taxes"], q["total"]) == (48000, 0, 0, 48000)
    assert q["refundable"] is True
    assert q["cancellationPolicy"].startswith("Free cancellation until 48 hours")
    assert q["expiresAt"] == "2026-12-07T04:45:00Z"  # 15 minutes
    assert q["id"].startswith("qte_")


def test_quote_total_is_whole_rupees(client: TestClient) -> None:
    _, me = account(client)
    q = quote(
        client,
        me,
        hotelId="htl_brick",
        roomId="rm_brick",
        checkIn="2026-12-08",
        checkOut="2026-12-09",
        rooms=1,
        guests=1,
    )
    assert (q["subtotal"], q["total"]) == (3001, 3001)  # ₹3,000.50 rounds half up


def test_quote_errors(client: TestClient) -> None:
    _, me = account(client)
    cases = [
        (quote_body(checkIn="2026-12-01"), (400, "invalid_request")),
        (quote_body(guests=5), (400, "invalid_request")),  # 2 rooms of 2 guests
        (quote_body(hotelId="htl_nope"), (404, "not_found")),
        (quote_body(hotelId="htl_hidden", roomId="rm_hidden"), (404, "not_found")),
        (quote_body(roomId="rm_nope"), (404, "not_found")),
        # The villa is booked on the 9th.
        (
            quote_body(
                roomId="rm_cliff_villa",
                checkIn="2026-12-09",
                checkOut="2026-12-10",
                rooms=1,
                guests=2,
            ),
            (409, "sold_out"),
        ),
    ]
    for body, expected in cases:
        assert error(client.post(QUOTES, json=body, headers=me)) == expected, body
    assert (
        client.post(QUOTES, json=quote_body(guests=5), headers=me).json()["error"]["field"]
        == "guests"
    )
    assert error(client.post(QUOTES, json=quote_body())) == (401, "unauthorized")


def test_taxes_follow_the_configured_slabs(client: TestClient) -> None:
    from app.core.config import TaxSlab, settings

    _, me = account(client)
    saved = settings.room_tax_slabs
    settings.room_tax_slabs = [
        TaxSlab(up_to_paise=1_100_000, percent=5),
        TaxSlab(percent=18),
    ]
    try:
        q = quote(client, me, checkIn="2026-12-10", checkOut="2026-12-12", rooms=1, guests=2)
    finally:
        settings.room_tax_slabs = saved
    # Thursday ₹10,000 at 5% and Friday ₹12,000 at 18%.
    assert (q["subtotal"], q["taxes"], q["total"]) == (22000, 2660, 24660)


# Booking


def test_booking_holds_the_rooms_until_paid(client: TestClient) -> None:
    _, me = account(client)
    q = quote(
        client,
        me,
        roomId="rm_cliff_villa",
        checkIn="2026-12-14",
        checkOut="2026-12-15",
        rooms=1,
        guests=2,
    )
    response = book(client, me, q["id"])
    assert response.status_code == 201, response.text
    booking = response.json()["booking"]
    assert booking["status"] == "pendingPayment"
    assert booking["payBy"] == "2026-12-07T04:45:00Z"
    assert booking["reference"].startswith("TV-") and len(booking["reference"]) == 9
    assert booking["room"] == {"id": "rm_cliff_villa", "name": "Villa"}
    assert (booking["totalPrice"], booking["refundStatus"], booking["refundAmount"]) == (
        15000,
        "none",
        0,
    )

    # The only villa is held: nobody else can quote or book it.
    _, other = account(client, "ravi@example.com", "9000000001")
    details = client.get(
        "/api/v1/hotels/htl_cliff",
        params={"checkIn": "2026-12-14", "checkOut": "2026-12-15", "rooms": 1, "guests": 2},
    ).json()["hotel"]
    villa = next(r for r in details["rooms"] if r["id"] == "rm_cliff_villa")
    assert villa["availability"] == "soldOut"
    body = quote_body(
        roomId="rm_cliff_villa", checkIn="2026-12-14", checkOut="2026-12-15", rooms=1, guests=2
    )
    assert error(client.post(QUOTES, json=body, headers=other)) == (409, "sold_out")

    # Waiting for payment, it isn't in My bookings yet, but can be opened.
    assert client.get(BOOKINGS, headers=me).json() == {"bookings": []}
    opened = client.get(f"{BOOKINGS}/{booking['id']}", headers=me)
    assert opened.json()["booking"] == booking
    assert error(client.get(f"{BOOKINGS}/{booking['id']}", headers=other)) == (404, "not_found")


def test_retries_and_reuse(client: TestClient, clock: Clock) -> None:
    _, me = account(client)
    first, second = quote(client, me), quote(client, me)
    made = book(client, me, first["id"], key="tap-1")
    assert made.status_code == 201

    retry = book(client, me, first["id"], key="tap-1")
    assert retry.status_code == 200
    assert retry.json()["booking"]["id"] == made.json()["booking"]["id"]

    assert error(book(client, me, second["id"], key="tap-1")) == (409, "idempotency_key_reused")
    assert error(book(client, me, first["id"], key="tap-2")) == (409, "quote_used")
    assert error(client.post(BOOKINGS, json={"quoteId": second["id"]}, headers=me)) == (
        400,
        "invalid_request",
    )

    _, other = account(client, "ravi@example.com", "9000000001")
    assert error(book(client, other, second["id"])) == (404, "not_found")

    clock.advance(minutes=16)
    assert error(book(client, me, second["id"], key="tap-3")) == (409, "quote_expired")


def test_both_double_rooms_then_sold_out(client: TestClient) -> None:
    _, me = account(client)
    first = quote(client, me)  # both rooms
    assert book(client, me, first["id"]).status_code == 201
    body = quote_body(rooms=1, guests=2)
    assert error(client.post(QUOTES, json=body, headers=me)) == (409, "sold_out")


def test_a_quote_taken_meanwhile_is_sold_out(client: TestClient) -> None:
    _, me = account(client)
    _, other = account(client, "ravi@example.com", "9000000001")
    mine, theirs = quote(client, me), quote(client, other)
    assert book(client, other, theirs["id"]).status_code == 201
    assert error(book(client, me, mine["id"])) == (409, "sold_out")


def test_paused_bookings(client: TestClient, docs: MemoryDocuments) -> None:
    _, me = account(client)
    q = quote(client, me)
    asyncio.run(docs.set(store.SWITCHES_PATH, {"bookings_paused": True}))
    assert error(book(client, me, q["id"])) == (503, "bookings_paused")


async def test_last_room_goes_to_exactly_one_of_many(any_documents: Documents) -> None:
    """Many people book the only villa at the same moment: one gets it."""
    docs = any_documents
    await write_hotels(docs, catalogue_hotels())
    catalogue = CatalogueService(await read_catalogue(docs, TODAY), "http://x")
    service = BookingService(docs, catalogue, now=NOW, today=TODAY, tax_slabs=[])
    stay = Stay(TODAY + timedelta(days=7), TODAY + timedelta(days=8), 1, 2)
    quotes = [
        await service.quote(f"user{i}", "htl_cliff", "rm_cliff_villa", stay, None) for i in range(5)
    ]

    async def attempt(i: int) -> str:
        try:
            await service.book(f"user{i}", quotes[i].id, f"key{i}", None)
        except Exception as exc:
            return getattr(exc, "code", type(exc).__name__)
        return "booked"

    results = await asyncio.gather(*(attempt(i) for i in range(5)))
    assert sorted(results) == ["booked", "sold_out", "sold_out", "sold_out", "sold_out"]
    night = await docs.get("hotels/htl_cliff/rooms/rm_cliff_villa/nights/2026-12-14")
    assert night is not None and (night["held"], night["booked"]) == (1, 0)


# Unpaid holds


def test_unpaid_hold_expires_and_frees_the_rooms(
    client: TestClient,
    docs: MemoryDocuments,
    clock: Clock,
    gateway: MockGateway,
    notifications: MemoryNotifications,
) -> None:
    _, me = account(client)
    booking = book(client, me, quote(client, me)["id"]).json()["booking"]

    clock.advance(minutes=14)
    report = asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    assert report.expired == 0
    clock.advance(minutes=2)
    report = asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    assert report.expired == 1

    expired = client.get(f"{BOOKINGS}/{booking['id']}", headers=me).json()["booking"]
    assert expired["status"] == "expired" and "payBy" not in expired
    assert client.get(BOOKINGS, headers=me).json() == {"bookings": []}
    assert book(client, me, quote(client, me)["id"], key="again").status_code == 201


def test_cancelling_before_paying_frees_the_rooms(client: TestClient) -> None:
    _, me = account(client)
    booking = book(client, me, quote(client, me)["id"]).json()["booking"]
    preview = client.get(f"{BOOKINGS}/{booking['id']}/cancellation", headers=me).json()
    assert preview["cancellation"]["allowed"] is True
    assert preview["cancellation"]["refundAmount"] == 0
    cancelled = client.post(f"{BOOKINGS}/{booking['id']}/cancel", headers=me)
    assert cancelled.json()["booking"]["status"] == "expired"
    assert book(client, me, quote(client, me)["id"], key="again").status_code == 201


# Offers at checkout


WELCOME = OfferRecord(
    code="WELCOME10",
    title="10% off",
    benefit="10% off",
    terms="Once per guest.",
    image="demo/offer_welcome10.png",
    starts_on=TODAY - timedelta(days=1),
    ends_on=TODAY + timedelta(days=30),
    percent_off=10,
    max_discount_paise=400_000,
    min_spend_paise=1_000_000,
    per_user_limit=1,
    total_limit=2,
)


def test_offer_codes(
    client: TestClient,
    docs: MemoryDocuments,
    clock: Clock,
    gateway: MockGateway,
    notifications: MemoryNotifications,
) -> None:
    asyncio.run(save_offer(docs, WELCOME))
    uid, me = account(client)
    q = quote(client, me, offerCode=" welcome10 ")
    # 10% of ₹48,000 is ₹4,800, capped at ₹4,000.
    assert (q["subtotal"], q["discount"], q["total"], q["offerCode"]) == (
        48000,
        4000,
        44000,
        "WELCOME10",
    )
    one_room = quote(client, me, offerCode="WELCOME10", rooms=1, guests=2)
    assert (one_room["subtotal"], one_room["discount"]) == (24000, 2400)
    booking = book(client, me, one_room["id"]).json()["booking"]
    assert (booking["discount"], booking["totalPrice"], booking["offerCode"]) == (
        2400,
        21600,
        "WELCOME10",
    )
    assert asyncio.run(uses_by(docs, "WELCOME10", uid)) == 1

    # Once per guest: a second quote is refused with the reason.
    response = client.post(
        QUOTES, json=quote_body(offerCode="WELCOME10", rooms=1, guests=2), headers=me
    )
    assert error(response) == (400, "offer_not_applicable")
    assert response.json()["error"] == {
        "code": "offer_not_applicable",
        "message": "You've already used this offer.",
        "field": "offerCode",
    }

    # An unpaid booking gives its use back when its hold ends.
    clock.advance(minutes=16)
    asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    assert asyncio.run(uses_by(docs, "WELCOME10", uid)) == 0
    offer = asyncio.run(get_offer(docs, "WELCOME10"))
    assert offer is not None and offer.used == 0


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"code": "NOPE"}, "This code isn't valid."),
        ({"active": False}, "This code isn't valid."),
        ({"starts_on": TODAY + timedelta(days=1)}, "This offer hasn't started yet."),
        ({"ends_on": TODAY - timedelta(days=1)}, "This offer has ended."),
        ({"cities": ("Bangalore",)}, "This offer doesn't apply to this hotel."),
        ({"hotel_ids": ("htl_hut",)}, "This offer doesn't apply to this hotel."),
        ({"min_spend_paise": 5_000_000}, "This offer needs a stay of at least ₹50,000."),
        ({"used": 2}, "This offer has been fully used."),
    ],
)
def test_offer_refusals(
    client: TestClient, docs: MemoryDocuments, changes: dict[str, Any], reason: str
) -> None:
    from dataclasses import replace

    from app.core.documents import dump

    offer = replace(WELCOME, **{k: v for k, v in changes.items() if k != "code"})
    asyncio.run(docs.set(f"offers/{WELCOME.code}", dump(offer)))
    _, me = account(client)
    code = changes.get("code", "WELCOME10")
    response = client.post(QUOTES, json=quote_body(offerCode=code), headers=me)
    assert response.json()["error"]["message"] == reason


def test_offer_limit_holds_between_quote_and_booking(
    client: TestClient, docs: MemoryDocuments
) -> None:
    from dataclasses import replace

    asyncio.run(save_offer(docs, replace(WELCOME, total_limit=1)))
    _, me = account(client)
    _, other = account(client, "ravi@example.com", "9000000001")
    mine = quote(client, me, offerCode="WELCOME10", rooms=1, guests=2)
    theirs = quote(client, other, offerCode="WELCOME10", rooms=1, guests=2)
    assert book(client, other, theirs["id"]).status_code == 201
    assert error(book(client, me, mine["id"])) == (409, "offer_unavailable")


def test_live_offers_on_the_homepage(client: TestClient, docs: MemoryDocuments) -> None:
    from dataclasses import replace

    asyncio.run(save_offer(docs, WELCOME))
    asyncio.run(save_offer(docs, replace(WELCOME, code="OLD", ends_on=TODAY - timedelta(days=1))))
    asyncio.run(save_offer(docs, replace(WELCOME, code="OFF", active=False)))
    offers = client.get("/api/v1/offers").json()["offers"]
    assert offers == [
        {
            "code": "WELCOME10",
            "benefit": "10% off",
            "title": "10% off",
            "terms": "Once per guest.",
            "imageUrl": "http://127.0.0.1:8000/media/demo/offer_welcome10.png",
        }
    ]
