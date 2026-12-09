"""Picking a room on the floor plan: the layout, and a picked room held, booked and
freed with the booking.

The test hotel's Sea Double (conftest) has two rooms: 101 on floor 1 and 201 on
floor 2, in a building of 2 floors. Its Villa isn't numbered. Today is Monday
7 December 2026.
"""

import asyncio
from typing import Any

from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from app.features.notifications.repository import MemoryNotifications
from app.integrations.payments.mock import MockGateway
from app.workers.jobs import run_jobs
from tests.conftest import Clock, account
from tests.test_booking import BOOKINGS, book, error, quote, quote_body
from tests.test_payments import pay, start, verify

LAYOUT = "/api/v1/hotels/htl_cliff/rooms/rm_cliff_double/layout"
STAY: dict[str, str | int] = {
    "checkIn": "2026-12-14",
    "checkOut": "2026-12-16",
    "rooms": 1,
    "guests": 2,
}


def free_rooms(client: TestClient, **stay: str | int) -> dict[str, bool]:
    response = client.get(LAYOUT, params=STAY | stay)
    assert response.status_code == 200, response.text
    return {
        r["number"]: r["available"] for f in response.json()["layout"]["floors"] for r in f["rooms"]
    }


def pick(
    client: TestClient, me: dict[str, str], number: str, key: str = "key-1", **stay: Any
) -> Any:
    body = {"checkIn": "2026-12-14", "checkOut": "2026-12-16", "rooms": 1, "guests": 2} | stay
    q = quote(client, me, roomNumber=number, **body)
    assert q["roomNumber"] == number
    return book(client, me, q["id"], key=key)


def test_the_floor_plan(client: TestClient) -> None:
    layout = client.get(LAYOUT).json()["layout"]
    assert layout["hotelId"] == "htl_cliff" and layout["hotelName"] == "Cliff Resort"
    assert layout["floorCount"] == 2
    assert layout["floors"] == [
        {"number": 1, "rooms": [{"number": "101", "available": True}]},
        {"number": 2, "rooms": [{"number": "201", "available": True}]},
    ]
    # The room as on the details page, at its usual price without a stay.
    assert layout["room"]["id"] == "rm_cliff_double"
    assert layout["room"]["pricePerNight"] == 10000 and "availability" not in layout["room"]
    with_stay = client.get(LAYOUT, params=STAY).json()["layout"]
    assert with_stay["room"]["availability"] == "available"


def test_no_floor_plan(client: TestClient) -> None:
    villa = client.get("/api/v1/hotels/htl_cliff/rooms/rm_cliff_villa/layout")
    assert error(villa) == (404, "not_found")  # the hotel assigns it
    assert client.get("/api/v1/hotels/htl_cliff/rooms/rm_nope/layout").status_code == 404
    assert client.get("/api/v1/hotels/htl_nope/rooms/rm_cliff_double/layout").status_code == 404
    partial = client.get(LAYOUT, params={"checkIn": "2026-12-14"})
    assert error(partial) == (400, "invalid_request")


def test_a_picked_room_is_held_for_its_nights_only(client: TestClient) -> None:
    _, me = account(client)
    booking = pick(client, me, "101").json()["booking"]
    assert booking["room"] == {"id": "rm_cliff_double", "name": "Sea Double", "number": "101"}
    assert free_rooms(client) == {"101": False, "201": True}
    # Overlapping by one night, and the nights either side.
    assert free_rooms(client, checkIn="2026-12-15", checkOut="2026-12-17")["101"] is False
    assert free_rooms(client, checkIn="2026-12-12", checkOut="2026-12-14")["101"] is True
    assert free_rooms(client, checkIn="2026-12-16", checkOut="2026-12-18")["101"] is True

    _, other = account(client, "ravi@example.com", "9000000000")
    taken = client.post("/api/v1/quotes", json=quote_body(roomNumber="101", **STAY), headers=other)
    assert error(taken) == (409, "room_taken")
    assert pick(client, other, "201").status_code == 201
    # Both rooms gone: the type is sold out, so no room is free to pick.
    assert free_rooms(client) == {"101": False, "201": False}


def test_wrong_numbers_and_a_race(client: TestClient) -> None:
    _, me = account(client)
    wrong = client.post("/api/v1/quotes", json=quote_body(roomNumber="999", **STAY), headers=me)
    assert error(wrong) == (400, "invalid_request")
    assert wrong.json()["error"]["field"] == "roomNumber"
    villa = quote_body(roomId="rm_cliff_villa", roomNumber="101", **STAY)
    assert error(client.post("/api/v1/quotes", json=villa, headers=me))[0] == 400
    two = client.post(
        "/api/v1/quotes", json=quote_body(roomNumber="101", **(STAY | {"rooms": 2})), headers=me
    )
    assert (error(two), two.json()["error"]["field"]) == ((400, "invalid_request"), "roomNumber")

    # Two guests quote room 101; whoever books first gets it.
    _, other = account(client, "ravi@example.com", "9000000000")
    mine = quote(client, me, roomNumber="101", **STAY)
    theirs = quote(client, other, roomNumber="101", **STAY)
    assert book(client, me, mine["id"]).status_code == 201
    assert error(book(client, other, theirs["id"])) == (409, "room_taken")
    # Without a number, the hotel assigns the other room.
    assert book(client, other, quote(client, other, **STAY)["id"], key="k2").status_code == 201


def test_cancelling_frees_the_picked_room(client: TestClient) -> None:
    _, me = account(client)
    unpaid = pick(client, me, "101").json()["booking"]
    client.post(f"{BOOKINGS}/{unpaid['id']}/cancel", headers=me)
    assert free_rooms(client)["101"] is True

    paid = pick(client, me, "101", key="key-2").json()["booking"]
    response = verify(client, me, paid["id"], pay(client, start(client, me, paid["id"])["orderId"]))
    assert response.json()["booking"]["room"]["number"] == "101"
    assert free_rooms(client)["101"] is False
    client.post(f"{BOOKINGS}/{paid['id']}/cancel", headers=me)
    assert free_rooms(client)["101"] is True


def test_a_late_payment_keeps_the_room_unless_it_was_taken(
    client: TestClient,
    docs: MemoryDocuments,
    clock: Clock,
    gateway: MockGateway,
    notifications: MemoryNotifications,
) -> None:
    _, me = account(client)
    _, other = account(client, "ravi@example.com", "9000000000")
    mine = pick(client, me, "101").json()["booking"]
    order = start(client, me, mine["id"])["orderId"]
    clock.advance(minutes=16)
    asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    assert free_rooms(client)["101"] is True  # the hold ended

    # Someone else picks 101 meanwhile; the late payment still gets a room.
    assert pick(client, other, "101", key="theirs").status_code == 201
    late = verify(client, me, mine["id"], pay(client, order)).json()["booking"]
    assert late["status"] == "upcoming"
    assert "number" not in late["room"]  # the hotel assigns one
    assert free_rooms(client) == {"101": False, "201": False}
