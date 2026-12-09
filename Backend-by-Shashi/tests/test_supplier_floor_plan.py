"""Suppliers numbering their rooms: the floor plan guests pick from goes live with the
rest of the hotel, after review."""

import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from tests.conftest import account
from tests.test_portals import approved_supplier, live_hotel, manager, regions

__all__ = ["regions"]  # the portal tests' regions, set up for each test here too

STAY = "checkIn=2026-12-14&checkOut=2026-12-16&rooms=1&guests=2"
UNITS = [
    {"number": "101", "floor": 1},
    {"number": "102", "floor": 1},
    {"number": "201", "floor": 2},
]


def change(
    client: TestClient, supplier: dict[str, str], hotel_id: str, **content: Any
) -> tuple[Any, Any]:
    """Saves content changes to the draft; returns the response and the draft."""
    current = client.get(f"/api/v1/supplier/hotels/{hotel_id}", headers=supplier).json()["draft"]
    rooms = content.pop("rooms", None)
    body = current["content"] | content
    if rooms is not None:
        body["rooms"] = [r | changes for r, changes in zip(body["rooms"], rooms, strict=True)]
    response = client.put(
        f"/api/v1/supplier/hotels/{hotel_id}",
        json={"content": body, "version": current["version"]},
        headers=supplier,
    )
    return response, response.json().get("draft")


def send(client: TestClient, supplier: dict[str, str], reviewer: dict[str, str], draft: Any) -> Any:
    sent = client.post(
        f"/api/v1/supplier/hotels/{draft['hotelId']}/submit",
        json={"version": draft["version"]},
        headers=supplier,
    ).json()["draft"]
    return client.post(
        f"/api/v1/admin/hotels/{draft['hotelId']}/decision",
        json={"decision": "approve", "version": sent["version"]},
        headers=reviewer,
    )


def layout(client: TestClient, hotel_id: str, room_id: str) -> Any:
    return client.get(f"/api/v1/hotels/{hotel_id}/rooms/{room_id}/layout?{STAY}")


def test_numbering_rooms(client: TestClient, docs: MemoryDocuments) -> None:
    _, reviewer = manager(client, docs, "goa@example.com", "goa")
    _, supplier = approved_supplier(client, docs, reviewer)
    hotel = live_hotel(client, supplier, reviewer)
    hotel_id, room_id = hotel["hotelId"], hotel["content"]["rooms"][0]["id"]
    assert hotel["content"].get("floors") is None and hotel["content"]["rooms"][0]["units"] == []
    assert layout(client, hotel_id, room_id).status_code == 404  # no numbers, no floor plan

    def refused(**content: Any) -> str:
        response, _ = change(client, supplier, hotel_id, **content)
        assert response.status_code == 400, response.text
        field: str = response.json()["error"]["field"]
        return field

    assert refused(rooms=[{"units": UNITS}]) == "floors"
    assert refused(floors=2, rooms=[{"units": UNITS[:2]}]) == "rooms"  # 3 rooms, 2 numbers
    assert refused(floors=2, rooms=[{"units": [UNITS[0], UNITS[0], UNITS[2]]}]) == "rooms"
    assert refused(floors=1, rooms=[{"units": UNITS}]) == "rooms"  # 201 is above the top floor
    assert refused(floors=2, rooms=[{"units": [*UNITS[:2], {"number": "201"}]}]) == "content"

    _, draft = change(client, supplier, hotel_id, floors=2, rooms=[{"units": UNITS}])
    assert draft["content"]["rooms"][0]["units"] == UNITS
    # Not shown to guests until approved.
    assert layout(client, hotel_id, room_id).status_code == 404
    assert send(client, supplier, reviewer, draft).status_code == 200

    plan = layout(client, hotel_id, room_id).json()["layout"]
    assert plan["floorCount"] == 2
    assert [(f["number"], [u["number"] for u in f["rooms"]]) for f in plan["floors"]] == [
        (1, ["101", "102"]),
        (2, ["201"]),
    ]


def test_a_booked_number_stays(client: TestClient, docs: MemoryDocuments) -> None:
    _, reviewer = manager(client, docs, "goa@example.com", "goa")
    _, supplier = approved_supplier(client, docs, reviewer)
    hotel_id = live_hotel(client, supplier, reviewer)["hotelId"]
    _, draft = change(client, supplier, hotel_id, floors=2, rooms=[{"units": UNITS}])
    send(client, supplier, reviewer, draft)
    room_id = draft["content"]["rooms"][0]["id"]

    # A guest picks room 201.
    _, guest = account(client, "guest@example.com", "9000000002")
    quote = client.post(
        "/api/v1/quotes",
        json={
            "hotelId": hotel_id,
            "roomId": room_id,
            "checkIn": "2026-12-14",
            "checkOut": "2026-12-16",
            "rooms": 1,
            "guests": 2,
            "roomNumber": "201",
        },
        headers=guest,
    ).json()["quote"]
    booked = client.post(
        "/api/v1/bookings",
        json={"quoteId": quote["id"]},
        headers=guest | {"Idempotency-Key": str(uuid.uuid4())},
    )
    assert booked.status_code == 201, booked.text

    # Renumbering 201 away is refused at approval; other numbers can change.
    renumbered = [*UNITS[:2], {"number": "202", "floor": 2}]
    _, draft = change(client, supplier, hotel_id, rooms=[{"units": renumbered}])
    refused = send(client, supplier, reviewer, draft)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "rooms_in_use")
    assert "201" in refused.json()["error"]["message"]
    # The draft stays in review; the reviewer sends it back.
    pending = client.get(f"/api/v1/supplier/hotels/{hotel_id}", headers=supplier).json()["draft"]
    assert pending["status"] == "pending"
    rejected = client.post(
        f"/api/v1/admin/hotels/{hotel_id}/decision",
        json={"decision": "reject", "version": pending["version"], "reason": "Room 201 is booked"},
        headers=reviewer,
    )
    assert rejected.status_code == 200, rejected.text

    kept = [{"number": "103", "floor": 1}, UNITS[1], UNITS[2]]
    _, draft = change(client, supplier, hotel_id, rooms=[{"units": kept}])
    assert send(client, supplier, reviewer, draft).status_code == 200
    plan = layout(client, hotel_id, room_id).json()["layout"]
    assert {u["number"]: u["available"] for f in plan["floors"] for u in f["rooms"]} == {
        "103": True,
        "102": True,
        "201": False,
    }
