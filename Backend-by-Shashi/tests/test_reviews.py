"""Reviews: writing one after a stay, the hotel's page, admins hiding text, and what
happens to a deleted account's reviews."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from app.features.reviews.repository import get_review, review_id
from app.features.reviews.router import author_name
from app.features.room_booking.repository import BookingState, save_booking
from tests.conftest import account, make_booking

# Today in the tests is Monday 7 December 2026; htl_cliff starts at 4.8 from 2000 reviews.


async def past_stay(
    docs: MemoryDocuments,
    uid: str,
    id: str = "b1",
    check_in: date = date(2026, 11, 1),
    check_out: date = date(2026, 11, 3),
    **fields: object,
) -> str:
    defaults: dict[str, object] = {"hotel_id": "htl_cliff", "guest_name": "Asha Raman"}
    await save_booking(docs, make_booking(uid, id, check_in, check_out, **(defaults | fields)))
    return id


async def admin(client: TestClient, docs: MemoryDocuments) -> dict[str, str]:
    uid, headers = account(client, "root@example.com", phone="9000000001")
    await docs.merge(
        f"staff/{uid}", {"uid": uid, "roles": ["admin"], "region_ids": [], "version": 1}
    )
    return headers


def hotel_page(client: TestClient) -> dict[str, object]:
    response = client.get("/api/v1/hotels/htl_cliff/reviews")
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


@pytest.mark.parametrize(
    ("full_name", "shown"),
    [("Asha Raman", "Asha R."), ("asha k raman", "asha R."), ("Asha", "Asha"), (None, "Guest")],
)
def test_author_name(full_name: str | None, shown: str) -> None:
    assert author_name(full_name) == shown


async def test_reviewing_a_stay(client: TestClient, docs: MemoryDocuments) -> None:
    uid, me = account(client)
    booking = await past_stay(docs, uid)
    assert client.get(f"/api/v1/bookings/{booking}/review", headers=me).status_code == 404

    response = client.post(
        f"/api/v1/bookings/{booking}/review",
        json={"rating": 5, "text": "  Lovely sea view.  "},
        headers=me,
    )
    assert response.status_code == 201, response.text
    mine = response.json()["review"]
    assert (mine["rating"], mine["text"], mine["stayedIn"], mine["hidden"]) == (
        5,
        "Lovely sea view.",
        "2026-11",
        False,
    )
    assert client.get(f"/api/v1/bookings/{booking}/review", headers=me).json()["review"] == mine

    # Counted in the hotel's rating at once: (4.8 × 2000 + 5) / 2001, to two places.
    page = hotel_page(client)
    assert (page["rating"], page["reviewCount"]) == (4.8, 2001)
    assert page["reviews"] == [
        {
            "id": mine["id"],
            "authorName": "Asha R.",
            "rating": 5,
            "text": "Lovely sea view.",
            "stayedIn": "2026-11",
        }
    ]
    details = client.get("/api/v1/hotels/htl_cliff").json()
    assert details["hotel"]["reviewCount"] == 2001

    again = client.post(f"/api/v1/bookings/{booking}/review", json={"rating": 1}, headers=me)
    assert (again.status_code, again.json()["error"]["code"]) == (409, "already_reviewed")
    assert hotel_page(client)["reviewCount"] == 2001


async def test_only_finished_paid_stays(client: TestClient, docs: MemoryDocuments) -> None:
    uid, me = account(client)
    other, _ = account(client, "ravi@example.com", "9000000000")
    stays = {
        "upcoming": await past_stay(
            docs, uid, "b2", check_in=date(2026, 12, 20), check_out=date(2026, 12, 22)
        ),
        "cancelled": await past_stay(docs, uid, "b3", state=BookingState.CANCELLED),
        "unpaid": await past_stay(docs, uid, "b4", state=BookingState.EXPIRED),
    }
    for booking in stays.values():
        response = client.post(f"/api/v1/bookings/{booking}/review", json={"rating": 4}, headers=me)
        assert (response.status_code, response.json()["error"]["code"]) == (409, "not_reviewable")

    # Someone else's stay, or none at all.
    theirs = await past_stay(docs, other, "b5")
    for booking in (theirs, "b_nope"):
        response = client.post(f"/api/v1/bookings/{booking}/review", json={"rating": 4}, headers=me)
        assert response.status_code == 404
    assert client.get(f"/api/v1/bookings/{theirs}/review", headers=me).status_code == 404

    # Check-out day itself is fine.
    today = await past_stay(
        docs, uid, "b6", check_in=date(2026, 12, 5), check_out=date(2026, 12, 7)
    )
    assert (
        client.post(f"/api/v1/bookings/{today}/review", json={"rating": 4}, headers=me).status_code
        == 201
    )

    for body in ({"rating": 0}, {"rating": 6}, {"rating": 3, "text": "x" * 2001}, {}):
        response = client.post(f"/api/v1/bookings/{today}/review", json=body, headers=me)
        assert response.status_code == 400, body
    assert client.post("/api/v1/bookings/b1/review", json={"rating": 4}).status_code == 401


async def test_the_hotel_page(client: TestClient, docs: MemoryDocuments) -> None:
    uid, me = account(client)
    for n, (rating, text) in enumerate([(3, "Fine."), (4, ""), (5, "Great.")]):
        booking = await past_stay(docs, uid, f"b{n}")
        response = client.post(
            f"/api/v1/bookings/{booking}/review", json={"rating": rating, "text": text}, headers=me
        )
        assert response.status_code == 201

    page = hotel_page(client)
    # All three ratings count; a rating without words isn't listed.
    assert page["reviewCount"] == 2003
    assert sorted(r["text"] for r in page["reviews"]) == ["Fine.", "Great."]  # type: ignore[attr-defined]

    assert client.get("/api/v1/hotels/htl_nope/reviews").status_code == 404
    empty = client.get("/api/v1/hotels/htl_hut/reviews").json()
    assert empty["reviews"] == []


async def test_admins_hide_text(client: TestClient, docs: MemoryDocuments) -> None:
    uid, me = account(client)
    booking = await past_stay(docs, uid)
    review = client.post(
        f"/api/v1/bookings/{booking}/review", json={"rating": 1, "text": "Rude words."}, headers=me
    ).json()["review"]
    staff = await admin(client, docs)
    url = f"/api/v1/admin/reviews/{review['id']}/visibility"

    assert client.get("/api/v1/admin/reviews?hotelId=htl_cliff", headers=me).status_code == 403
    assert client.put(url, json={"hidden": True, "reason": "x"}, headers=me).status_code == 403

    no_reason = client.put(url, json={"hidden": True, "reason": "  "}, headers=staff)
    assert (no_reason.status_code, no_reason.json()["error"]["field"]) == (400, "reason")
    missing = "/api/v1/admin/reviews/rev_nope/visibility"
    assert client.put(missing, json={"hidden": False}, headers=staff).status_code == 404

    hidden = client.put(url, json={"hidden": True, "reason": "Abusive"}, headers=staff)
    assert hidden.status_code == 200, hidden.text
    assert (hidden.json()["review"]["hidden"], hidden.json()["review"]["hiddenReason"]) == (
        True,
        "Abusive",
    )
    page = hotel_page(client)
    assert (page["reviews"], page["reviewCount"]) == ([], 2001)  # the rating still counts
    assert client.get(f"/api/v1/bookings/{booking}/review", headers=me).json()["review"]["hidden"]

    listed = client.get("/api/v1/admin/reviews?hotelId=htl_cliff", headers=staff).json()
    assert [(r["id"], r["authorName"], r["hidden"]) for r in listed["reviews"]] == [
        (review["id"], "Asha R.", True)
    ]

    shown = client.put(url, json={"hidden": False}, headers=staff).json()["review"]
    assert shown["hidden"] is False and "hiddenReason" not in shown
    assert len(hotel_page(client)["reviews"]) == 1  # type: ignore[arg-type]

    actions = [
        e["action"] for e in client.get("/api/v1/admin/audit", headers=staff).json()["entries"]
    ]
    assert sorted(actions) == ["review.hide", "review.show"]


async def test_deleting_the_account_keeps_reviews(
    client: TestClient, docs: MemoryDocuments
) -> None:
    uid, me = account(client)
    booking = await past_stay(docs, uid)
    client.post(
        f"/api/v1/bookings/{booking}/review", json={"rating": 5, "text": "Nice."}, headers=me
    )

    assert client.delete("/api/v1/me", headers=me).status_code == 204

    stored = await get_review(docs, review_id(booking))
    assert stored is not None
    assert (stored.author_name, stored.uid == uid) == ("Former guest", False)
    page = hotel_page(client)
    assert (page["reviewCount"], page["reviews"][0]["authorName"]) == (2001, "Former guest")  # type: ignore[index]


async def test_a_hotel_that_has_left(client: TestClient, docs: MemoryDocuments) -> None:
    uid, me = account(client)
    booking = await past_stay(docs, uid, hotel_id="htl_gone")
    response = client.post(f"/api/v1/bookings/{booking}/review", json={"rating": 4}, headers=me)
    assert response.status_code == 201
