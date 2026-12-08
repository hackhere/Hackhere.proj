"""The supplier portal and the admin/manager portal: applying, hotels going live through
review, rates, uploads, tours, staff access, regions, offers, switches, suspension and
the audit log."""

import asyncio
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from app.demo.images import gradient_png
from app.demo.samples import sample_panorama_png
from app.features.notifications.repository import MemoryNotifications
from tests.conftest import BASE_URL, TODAY, account, stay

REGIONS = {
    "goa": {"name": "Goa", "cities": ["Goa"]},
    "karnataka": {"name": "Karnataka", "cities": ["Bangalore", "Mysore"]},
}


@pytest.fixture(autouse=True)
def regions(docs: MemoryDocuments) -> None:
    docs.put_all((f"regions/{k}", v) for k, v in REGIONS.items())


def grant(docs: MemoryDocuments, uid: str, *roles: str, regions: tuple[str, ...] = ()) -> None:
    asyncio.run(
        docs.merge(
            f"staff/{uid}",
            {"uid": uid, "roles": list(roles), "region_ids": list(regions), "version": 1},
        )
    )


def manager(client: TestClient, docs: MemoryDocuments, email: str, *region_ids: str) -> Any:
    uid, headers = account(client, email, phone=f"9{abs(hash(email)) % 10**9:09d}")
    grant(docs, uid, "manager", regions=region_ids)
    return uid, headers


def admin(client: TestClient, docs: MemoryDocuments) -> Any:
    uid, headers = account(client, "root@example.com", phone="9000000001")
    grant(docs, uid, "admin")
    return uid, headers


APPLICATION = {
    "businessName": "Sunrise Stays",
    "contactName": "Ravi",
    "contactPhone": "9123456780",
    "address": "12 Beach Road, Goa",
    "regionIds": ["goa"],
}


def approved_supplier(
    client: TestClient, docs: MemoryDocuments, reviewer: dict[str, str]
) -> tuple[str, dict[str, str]]:
    uid, headers = account(client, "owner@example.com", phone="9123456789")
    created = client.post("/api/v1/supplier/applications", json=APPLICATION, headers=headers)
    assert created.status_code == 201, created.text
    app = created.json()["application"]
    decided = client.post(
        f"/api/v1/admin/applications/{app['id']}/decision",
        json={"decision": "approve", "version": app["version"]},
        headers=reviewer,
    )
    assert decided.status_code == 200, decided.text
    return uid, headers


def upload(
    client: TestClient,
    headers: dict[str, str],
    data: bytes,
    kind: str = "photo",
    content_type: str = "image/png",
) -> Any:
    started = client.post(
        "/api/v1/supplier/uploads",
        json={"kind": kind, "contentType": content_type, "sizeBytes": len(data)},
        headers=headers,
    )
    assert started.status_code == 201, started.text
    body = started.json()
    target = body["target"]
    assert target["url"].startswith(BASE_URL)
    put = client.put(target["url"], content=data, headers=target["headers"])
    assert put.status_code == 200, put.text
    return client.post(f"/api/v1/supplier/uploads/{body['upload']['id']}/complete", headers=headers)


def hotel_content(photo_id: str, **changes: Any) -> dict[str, Any]:
    return {
        "name": "Sunrise Bay",
        "area": "Candolim",
        "city": "Goa",
        "address": "1 Candolim Beach",
        "location": {"latitude": 15.51, "longitude": 73.76},
        "description": "Rooms by the sea.",
        "amenities": ["wifi", "pool"],
        "photos": [{"file": photo_id, "caption": "Front"}],
        "rooms": [
            {
                "name": "Sea view double",
                "maxGuests": 2,
                "beds": "1 king bed",
                "totalRooms": 3,
                "pricePerNight": 5000,
                "refundable": True,
                "freeCancellationHours": 48,
            }
        ],
    } | changes


def live_hotel(
    client: TestClient, supplier: dict[str, str], reviewer: dict[str, str]
) -> dict[str, Any]:
    photo = upload(client, supplier, gradient_png("x")).json()["upload"]["id"]
    draft = client.post(
        "/api/v1/supplier/hotels", json={"content": hotel_content(photo)}, headers=supplier
    ).json()["draft"]
    sent = client.post(
        f"/api/v1/supplier/hotels/{draft['hotelId']}/submit",
        json={"version": draft["version"]},
        headers=supplier,
    ).json()["draft"]
    approved = client.post(
        f"/api/v1/admin/hotels/{draft['hotelId']}/decision",
        json={"decision": "approve", "version": sent["version"]},
        headers=reviewer,
    )
    assert approved.status_code == 200, approved.text
    draft_out: dict[str, Any] = approved.json()["review"]["draft"]
    return draft_out


# Applying


def test_applying_and_being_approved(
    client: TestClient, docs: MemoryDocuments, notifications: MemoryNotifications
) -> None:
    _, goa = manager(client, docs, "goa@example.com", "goa")
    _, mysore = manager(client, docs, "ka@example.com", "karnataka")
    uid, headers = account(client, "owner@example.com", phone="9123456789")

    assert client.get("/api/v1/supplier/hotels", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/queue", headers=headers).status_code == 403
    refused = client.post(
        "/api/v1/supplier/applications",
        json=APPLICATION | {"regionIds": ["mars"]},
        headers=headers,
    )
    assert refused.status_code == 400

    created = client.post("/api/v1/supplier/applications", json=APPLICATION, headers=headers)
    assert created.status_code == 201
    app = created.json()["application"]
    assert app["status"] == "pending"
    again = client.post("/api/v1/supplier/applications", json=APPLICATION, headers=headers)
    assert again.json()["error"]["code"] == "already_applied"

    # Only the Goa manager sees it.
    assert [i["id"] for i in client.get("/api/v1/admin/queue", headers=goa).json()["items"]] == [
        app["id"]
    ]
    assert client.get("/api/v1/admin/queue", headers=mysore).json()["items"] == []
    assert client.get(f"/api/v1/admin/applications/{app['id']}", headers=mysore).status_code == 404

    url = f"/api/v1/admin/applications/{app['id']}/decision"
    stale = client.post(url, json={"decision": "approve", "version": 99}, headers=goa)
    assert stale.json()["error"]["code"] == "version_conflict"
    no_reason = client.post(url, json={"decision": "reject", "version": 1}, headers=goa)
    assert no_reason.status_code == 400
    ok = client.post(url, json={"decision": "approve", "version": 1}, headers=goa)
    assert ok.json()["application"]["status"] == "approved"
    twice = client.post(url, json={"decision": "reject", "version": 2, "reason": "x"}, headers=goa)
    assert twice.json()["error"]["code"] == "already_decided"

    org = client.get("/api/v1/supplier/organisation", headers=headers).json()["organisation"]
    assert org["name"] == "Sunrise Stays"
    assert org["members"] == [
        {"uid": uid, "role": "owner", "name": "Asha Raman", "email": "owner@example.com"}
    ]
    titles = [n.title for n in asyncio.run(notifications.list_for(uid))]
    assert "Supplier application approved" in titles


def test_reviewers_cannot_review_their_own(client: TestClient, docs: MemoryDocuments) -> None:
    uid, headers = manager(client, docs, "goa@example.com", "goa")
    app = client.post("/api/v1/supplier/applications", json=APPLICATION, headers=headers).json()[
        "application"
    ]
    refused = client.post(
        f"/api/v1/admin/applications/{app['id']}/decision",
        json={"decision": "approve", "version": 1},
        headers=headers,
    )
    assert refused.json()["error"]["code"] == "self_review"


def test_staff_members(client: TestClient, docs: MemoryDocuments) -> None:
    _, reviewer = admin(client, docs)
    owner, headers = approved_supplier(client, docs, reviewer)
    helper_uid, helper = account(client, "helper@example.com", phone="9123456781")

    missing = client.post(
        "/api/v1/supplier/organisation/staff",
        json={"email": "nobody@example.com"},
        headers=headers,
    )
    assert missing.status_code == 404
    added = client.post(
        "/api/v1/supplier/organisation/staff",
        json={"email": "helper@example.com"},
        headers=headers,
    )
    assert added.status_code == 204
    assert client.get("/api/v1/supplier/hotels", headers=helper).status_code == 200
    # Staff can't manage staff.
    assert (
        client.delete(f"/api/v1/supplier/organisation/staff/{owner}", headers=helper).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/supplier/organisation/staff/{helper_uid}", headers=headers
        ).status_code
        == 204
    )
    assert client.get("/api/v1/supplier/hotels", headers=helper).status_code == 403


# Hotels through review


def test_a_new_hotel_goes_live_after_review(
    client: TestClient, docs: MemoryDocuments, notifications: MemoryNotifications
) -> None:
    _, reviewer = manager(client, docs, "goa@example.com", "goa")
    uid, supplier = approved_supplier(client, docs, reviewer)

    bad = upload(client, supplier, b"not a picture" * 10)
    assert bad.json()["error"]["code"] == "invalid_file"
    photo = upload(client, supplier, gradient_png("x")).json()["upload"]
    assert photo["status"] == "ready" and photo["width"] == 1200

    wrong_city = client.post(
        "/api/v1/supplier/hotels",
        json={"content": hotel_content(photo["id"], city="Mysore")},
        headers=supplier,
    )
    assert wrong_city.json()["error"]["field"] == "city"
    draft = client.post(
        "/api/v1/supplier/hotels", json={"content": hotel_content(photo["id"])}, headers=supplier
    ).json()["draft"]
    hotel_id = draft["hotelId"]
    assert draft["status"] == "draft" and not draft["live"]
    assert draft["content"]["photos"][0]["imageUrl"].startswith(BASE_URL + "/media/files/")
    assert client.get(f"/api/v1/hotels/{hotel_id}").status_code == 404

    sent = client.post(
        f"/api/v1/supplier/hotels/{hotel_id}/submit",
        json={"version": draft["version"]},
        headers=supplier,
    ).json()["draft"]
    assert sent["status"] == "pending"
    edit = client.put(
        f"/api/v1/supplier/hotels/{hotel_id}",
        json={"content": hotel_content(photo["id"]), "version": sent["version"]},
        headers=supplier,
    )
    assert edit.json()["error"]["code"] == "in_review"

    queue = client.get("/api/v1/admin/queue", headers=reviewer).json()["items"]
    assert [(i["kind"], i["id"]) for i in queue] == [("hotel", hotel_id)]
    review = client.get(f"/api/v1/admin/hotels/{hotel_id}", headers=reviewer).json()["review"]
    assert review["orgName"] == "Sunrise Stays" and "live" not in review

    approved = client.post(
        f"/api/v1/admin/hotels/{hotel_id}/decision",
        json={"decision": "approve", "version": sent["version"]},
        headers=reviewer,
    ).json()["review"]["draft"]
    assert approved["status"] == "approved" and approved["live"]
    details = client.get(f"/api/v1/hotels/{hotel_id}").json()["hotel"]
    assert details["name"] == "Sunrise Bay"
    assert "/media/files/published/hotels/" in details["imageUrl"]
    assert client.get(details["imageUrl"]).status_code == 200
    titles = [n.title for n in asyncio.run(notifications.list_for(uid))]
    assert "Sunrise Bay is live" in titles

    # The supplier's next edit doesn't change what guests see until it's approved.
    current = client.get(f"/api/v1/supplier/hotels/{hotel_id}", headers=supplier).json()["draft"]
    content = current["content"]
    content["name"] = "Sunrise Bay Resort"
    edited = client.put(
        f"/api/v1/supplier/hotels/{hotel_id}",
        json={"content": content, "version": current["version"]},
        headers=supplier,
    ).json()["draft"]
    assert edited["status"] == "draft" and edited["live"]
    assert client.get(f"/api/v1/hotels/{hotel_id}").json()["hotel"]["name"] == "Sunrise Bay"
    sent = client.post(
        f"/api/v1/supplier/hotels/{hotel_id}/submit",
        json={"version": edited["version"]},
        headers=supplier,
    ).json()["draft"]
    review = client.get(f"/api/v1/admin/hotels/{hotel_id}", headers=reviewer).json()["review"]
    assert review["live"]["name"] == "Sunrise Bay"
    rejected = client.post(
        f"/api/v1/admin/hotels/{hotel_id}/decision",
        json={"decision": "reject", "version": sent["version"], "reason": "Name is wrong"},
        headers=reviewer,
    ).json()["review"]["draft"]
    assert rejected["status"] == "rejected" and rejected["reason"] == "Name is wrong"
    assert client.get(f"/api/v1/hotels/{hotel_id}").json()["hotel"]["name"] == "Sunrise Bay"


def test_other_organisations_cannot_see_a_hotel(client: TestClient, docs: MemoryDocuments) -> None:
    _, reviewer = admin(client, docs)
    _, supplier = approved_supplier(client, docs, reviewer)
    draft = live_hotel(client, supplier, reviewer)
    _, other = account(client, "other@example.com", phone="9123456782")
    app = client.post(
        "/api/v1/supplier/applications",
        json=APPLICATION | {"businessName": "Other"},
        headers=other,
    ).json()["application"]
    client.post(
        f"/api/v1/admin/applications/{app['id']}/decision",
        json={"decision": "approve", "version": 1},
        headers=reviewer,
    )
    assert (
        client.get(f"/api/v1/supplier/hotels/{draft['hotelId']}", headers=other).status_code == 404
    )


# Rates and availability


def test_rates_calendar(client: TestClient, docs: MemoryDocuments) -> None:
    _, reviewer = admin(client, docs)
    _, supplier = approved_supplier(client, docs, reviewer)
    draft = live_hotel(client, supplier, reviewer)
    hotel_id, room_id = draft["hotelId"], draft["content"]["rooms"][0]["id"]
    url = f"/api/v1/supplier/hotels/{hotel_id}/rooms/{room_id}/calendar"
    first, after = TODAY + timedelta(days=10), TODAY + timedelta(days=12)

    nights = client.get(
        url, params={"from": first.isoformat(), "to": after.isoformat()}, headers=supplier
    ).json()["nights"]
    assert [(n["price"], n["rooms"], n["closed"]) for n in nights] == [(5000, 3, False)] * 2

    changed = client.put(
        url,
        json={"from": first.isoformat(), "to": after.isoformat(), "price": 6500, "rooms": 1},
        headers=supplier,
    )
    assert changed.status_code == 200, changed.text
    assert [n["price"] for n in changed.json()["nights"]] == [6500, 6500]
    past = client.put(
        url,
        json={"from": (TODAY - timedelta(days=1)).isoformat(), "to": after.isoformat()},
        headers=supplier,
    )
    assert past.json()["error"]["field"] == "from"

    quote = client.post(
        "/api/v1/quotes",
        json={"hotelId": hotel_id, "roomId": room_id} | stay(first.isoformat(), after.isoformat()),
        headers=account(client, "guest@example.com", phone="9123456783")[1],
    )
    assert quote.status_code == 201, quote.text
    assert quote.json()["quote"]["subtotal"] == 13000

    closed = client.put(
        url,
        json={"from": first.isoformat(), "to": after.isoformat(), "closed": True},
        headers=supplier,
    )
    assert all(n["closed"] for n in closed.json()["nights"])


# Tours


def test_tours_go_live_after_review(client: TestClient, docs: MemoryDocuments) -> None:
    _, reviewer = admin(client, docs)
    _, supplier = approved_supplier(client, docs, reviewer)
    hotel_id = live_hotel(client, supplier, reviewer)["hotelId"]
    pano = upload(client, supplier, sample_panorama_png(), kind="panorama").json()["upload"]
    poster = upload(client, supplier, gradient_png("p")).json()["upload"]

    wrong = client.post(
        f"/api/v1/supplier/hotels/{hotel_id}/tours",
        json={
            "kind": "model",
            "uploadId": pano["id"],
            "posterUploadId": poster["id"],
            "title": "Lobby",
        },
        headers=supplier,
    )
    assert wrong.json()["error"]["field"] == "uploadId"
    tour = client.post(
        f"/api/v1/supplier/hotels/{hotel_id}/tours",
        json={
            "kind": "panorama",
            "uploadId": pano["id"],
            "posterUploadId": poster["id"],
            "title": "Lobby",
        },
        headers=supplier,
    ).json()["tour"]
    assert tour["status"] == "pending"
    assert client.get(f"/api/v1/hotels/{hotel_id}/tours").json()["tours"] == []

    review = client.get(f"/api/v1/admin/tours/{tour['id']}", headers=reviewer).json()["tour"]
    assert client.get(review["fileUrl"]).status_code == 200
    client.post(
        f"/api/v1/admin/tours/{tour['id']}/decision",
        json={"decision": "approve", "version": review["version"]},
        headers=reviewer,
    )
    listed = client.get(f"/api/v1/hotels/{hotel_id}/tours").json()["tours"]
    assert [t["id"] for t in listed] == [tour["id"]]
    assert client.get(listed[0]["posterUrl"]).status_code == 200
    one = client.get(f"/api/v1/tours/{tour['id']}").json()["tour"]
    assert client.get(one["file"]["url"]).content == sample_panorama_png()
    assert client.get(f"/api/v1/hotels/{hotel_id}").json()["hotel"]["has360"] is True

    assert (
        client.delete(f"/api/v1/supplier/tours/{tour['id']}", headers=supplier).status_code == 204
    )
    assert client.get(f"/api/v1/hotels/{hotel_id}").json()["hotel"]["has360"] is False


# Admin tools


def test_staff_access_and_the_last_admin(client: TestClient, docs: MemoryDocuments) -> None:
    root, headers = admin(client, docs)
    _, goa = manager(client, docs, "goa@example.com", "goa")
    assert client.get("/api/v1/admin/staff", headers=goa).status_code == 403

    found = client.get("/api/v1/admin/users", params={"email": "goa@example.com"}, headers=headers)
    user = found.json()["user"]
    assert user["roles"] == ["manager"] and user["regionIds"] == ["goa"]
    no_region = client.put(
        f"/api/v1/admin/users/{user['uid']}/access",
        json={"roles": ["manager"], "regionIds": [], "version": user["version"]},
        headers=headers,
    )
    assert no_region.json()["error"]["field"] == "regionIds"
    promoted = client.put(
        f"/api/v1/admin/users/{user['uid']}/access",
        json={"roles": ["manager"], "regionIds": ["goa", "karnataka"], "version": user["version"]},
        headers=headers,
    ).json()["user"]
    assert promoted["regionIds"] == ["goa", "karnataka"]

    me = client.get("/api/v1/admin/users", params={"email": "root@example.com"}, headers=headers)
    last = client.put(
        f"/api/v1/admin/users/{root}/access",
        json={"roles": [], "version": me.json()["user"]["version"]},
        headers=headers,
    )
    assert last.json()["error"]["code"] == "last_admin"
    assert {
        u["uid"] for u in client.get("/api/v1/admin/staff", headers=headers).json()["users"]
    } == {root, user["uid"]}


def test_regions(client: TestClient, docs: MemoryDocuments) -> None:
    _, headers = admin(client, docs)
    clash = client.put(
        "/api/v1/admin/regions/coast", json={"name": "Coast", "cities": ["Goa"]}, headers=headers
    )
    assert clash.json()["error"]["code"] == "city_in_other_region"
    assert (
        client.put(
            "/api/v1/admin/regions/Bad_Id", json={"name": "X", "cities": []}, headers=headers
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/v1/admin/regions/kerala",
            json={"name": "Kerala", "cities": ["Kochi"]},
            headers=headers,
        ).status_code
        == 204
    )
    names = [
        r["name"] for r in client.get("/api/v1/admin/regions", headers=headers).json()["regions"]
    ]
    assert names == ["Goa", "Karnataka", "Kerala"]
    manager(client, docs, "goa@example.com", "goa")
    assert client.delete("/api/v1/admin/regions/goa", headers=headers).json()["error"]["code"] == (
        "region_in_use"
    )
    assert client.delete("/api/v1/admin/regions/kerala", headers=headers).status_code == 204


def test_offers_and_switches(client: TestClient, docs: MemoryDocuments) -> None:
    _, headers = admin(client, docs)
    offer = {
        "code": "MONSOON",
        "title": "Monsoon sale",
        "benefit": "15% off",
        "terms": "Stays in Goa.",
        "image": "demo/offer.png",
        "startsOn": TODAY.isoformat(),
        "endsOn": (TODAY + timedelta(days=30)).isoformat(),
        "percentOff": 15,
        "maxDiscount": 2000,
        "cities": ["Goa"],
    }
    both = client.put(
        "/api/v1/admin/offers/MONSOON", json=offer | {"amountOff": 100}, headers=headers
    )
    assert both.status_code == 400
    saved = client.put("/api/v1/admin/offers/MONSOON", json=offer, headers=headers)
    assert saved.json()["offer"]["maxDiscount"] == 2000
    assert "MONSOON" in [o["code"] for o in client.get("/api/v1/offers").json()["offers"]]

    guest = account(client, "guest@example.com", phone="9123456783")[1]
    request = {"hotelId": "htl_hut", "roomId": "rm_hut"} | stay("2026-12-20", "2026-12-21")
    paused = client.put(
        "/api/v1/admin/switches",
        json={"bookingsPaused": True, "reason": "Payments incident"},
        headers=headers,
    )
    assert paused.json() == {"bookingsPaused": True}

    def book(key: str) -> int:
        quote = client.post("/api/v1/quotes", json=request, headers=guest).json()["quote"]
        return client.post(
            "/api/v1/bookings",
            json={"quoteId": quote["id"]},
            headers=guest | {"Idempotency-Key": key},
        ).status_code

    assert book("first") == 503
    client.put(
        "/api/v1/admin/switches",
        json={"bookingsPaused": False, "reason": "Fixed"},
        headers=headers,
    )
    assert book("second") == 201

    actions = [
        e["action"] for e in client.get("/api/v1/admin/audit", headers=headers).json()["entries"]
    ]
    # The test clock stands still, so all three have the same time.
    assert sorted(actions) == ["offer.save", "switches.change", "switches.change"]


def test_suspending_and_assigning_hotels(client: TestClient, docs: MemoryDocuments) -> None:
    _, headers = admin(client, docs)
    _, supplier = approved_supplier(client, docs, headers)
    org = client.get("/api/v1/admin/organisations", headers=headers).json()["organisations"][0]

    outside = client.post(
        f"/api/v1/admin/organisations/{org['id']}/hotels",
        json={"hotelId": "htl_brick", "reason": "Joined"},
        headers=headers,
    )
    assert outside.json()["error"]["field"] == "hotelId"
    assigned = client.post(
        f"/api/v1/admin/organisations/{org['id']}/hotels",
        json={"hotelId": "htl_hut", "reason": "Joined"},
        headers=headers,
    )
    assert assigned.json()["organisation"]["hotelIds"] == ["htl_hut"]
    mine = client.get("/api/v1/supplier/hotels", headers=supplier).json()["hotels"]
    assert [(h["hotelId"], h["live"], h["listed"]) for h in mine] == [("htl_hut", True, True)]

    suspended = client.put(
        f"/api/v1/admin/organisations/{org['id']}/suspension",
        json={"suspended": True, "reason": "Unpaid fees"},
        headers=headers,
    )
    assert suspended.json()["organisation"]["suspended"] is True
    assert client.get("/api/v1/hotels/htl_hut").status_code == 404
    refused = client.post(
        "/api/v1/supplier/hotels", json={"content": hotel_content("x")}, headers=supplier
    )
    assert refused.json()["error"]["code"] == "organisation_suspended"
    client.put(
        f"/api/v1/admin/organisations/{org['id']}/suspension",
        json={"suspended": False, "reason": "Paid"},
        headers=headers,
    )
    assert client.get("/api/v1/hotels/htl_hut").status_code == 200


def test_stats_by_region(client: TestClient, docs: MemoryDocuments) -> None:
    _, headers = admin(client, docs)
    _, goa = manager(client, docs, "goa@example.com", "goa")
    rows = client.get("/api/v1/admin/stats", headers=headers).json()["regions"]
    assert {r["regionName"] for r in rows} == {"Goa", "Karnataka", "Other cities"}
    mine = client.get("/api/v1/admin/stats", headers=goa).json()["regions"]
    assert [r["regionId"] for r in mine] == ["goa"]
    assert mine[0]["listedHotels"] == 2
