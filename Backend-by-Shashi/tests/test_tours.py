"""M11: tours, file checks and the local file storage."""

import asyncio
import struct
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from app.core.media import InvalidFile, check
from app.demo.images import gradient_png
from app.demo.samples import sample_panorama_png, sample_room_glb
from app.features.tours.repository import (
    TourRecord,
    TourStatus,
    refresh_tour_flags,
    save_tour,
)
from app.integrations.storage.local import LocalFileStorage
from tests.conftest import BASE_URL, NOW

# File checks


def jpeg(width: int, height: int) -> bytes:
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def webp(width: int, height: int) -> bytes:
    body = b"VP8X" + struct.pack("<I", 10) + b"\x00\x00\x00\x00"
    body += (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body


def test_pictures_are_read_from_their_bytes() -> None:
    png = gradient_png("x")  # 1200 x 800
    assert (check("photo", png, len(png)).width, check("photo", png, len(png)).height) == (
        1200,
        800,
    )
    assert check("photo", jpeg(1600, 900), 100).content_type == "image/jpeg"
    assert check("photo", webp(2000, 1000), 100).content_type == "image/webp"
    panorama = sample_panorama_png()
    assert check("panorama", panorama, len(panorama)).width == 2048
    model = sample_room_glb()
    assert check("model", model, len(model)).content_type == "model/gltf-binary"


@pytest.mark.parametrize(
    ("kind", "data", "reason"),
    [
        ("photo", jpeg(800, 600), "landscape and at least 1200"),
        ("photo", jpeg(1200, 1600), "landscape and at least 1200"),
        ("panorama", jpeg(4000, 3000), "twice as wide as tall"),
        ("panorama", webp(4096, 2048), "can't be a WEBP"),
        ("model", jpeg(1600, 900), "can't be a JPG"),
        ("photo", b"%PDF-1.7 not a picture", "isn't accepted"),
        ("model", sample_room_glb()[:-4], "incomplete"),
        ("photo", b"", "empty"),
    ],
)
def test_bad_files_are_refused(kind: Any, data: bytes, reason: str) -> None:
    with pytest.raises(InvalidFile) as refused:
        check(kind, data, len(data))
    assert reason in refused.value.reason


def test_size_limits() -> None:
    with pytest.raises(InvalidFile, match="over 10 MB"):
        check("photo", jpeg(1600, 900), 11 * 1024 * 1024)


# Tours


def tour(**changes: Any) -> TourRecord:
    fields: dict[str, Any] = {
        "id": "tour_1",
        "hotel_id": "htl_cliff",
        "kind": "panorama",
        "title": "Sea Double in 360°",
        "file": "tours/htl_cliff/tour_1.png",
        "content_type": "image/png",
        "size_bytes": 1234,
        "poster": "demo/tour_1.png",
        "status": TourStatus.APPROVED,
        "created_at": NOW,
        "room_id": "rm_cliff_double",
    }
    return TourRecord(**(fields | changes))


def add_tours(docs: MemoryDocuments, *tours: TourRecord) -> None:
    async def run() -> None:
        for item in tours:
            await save_tour(docs, item)
        for hotel_id in {t.hotel_id for t in tours}:
            await refresh_tour_flags(docs, hotel_id)

    asyncio.run(run())


def test_tours_of_a_hotel(client: TestClient, docs: MemoryDocuments) -> None:
    add_tours(
        docs,
        tour(),
        tour(id="tour_2", kind="model", status=TourStatus.PENDING),
        tour(
            id="tour_3",
            file="demo/sample-room.glb",
            kind="model",
            sample=True,
            created_at=NOW + timedelta(minutes=1),
            room_id=None,
        ),
    )
    listed = client.get("/api/v1/hotels/htl_cliff/tours").json()["tours"]
    assert listed == [
        {
            "id": "tour_1",
            "kind": "panorama",
            "title": "Sea Double in 360°",
            "roomId": "rm_cliff_double",
            "posterUrl": f"{BASE_URL}/media/demo/tour_1.png",
            "sample": False,
        },
        {
            "id": "tour_3",
            "kind": "model",
            "title": "Sea Double in 360°",
            "posterUrl": f"{BASE_URL}/media/demo/tour_1.png",
            "sample": True,
        },
    ]
    details = client.get("/api/v1/hotels/htl_cliff").json()["hotel"]
    assert (details["has360"], details["has3d"]) == (True, True)
    hut = client.get("/api/v1/hotels/htl_hut").json()["hotel"]
    assert (hut["has360"], hut["has3d"]) == (False, False)
    assert client.get("/api/v1/hotels/htl_nope/tours").status_code == 404


def test_tour_files_get_short_lived_links(
    client: TestClient, docs: MemoryDocuments, files: LocalFileStorage
) -> None:
    add_tours(docs, tour(), tour(id="tour_3", file="demo/sample-room.glb", sample=True))
    stored = files.file("tours/htl_cliff/tour_1.png")
    stored.parent.mkdir(parents=True)
    stored.write_bytes(b"\x89PNG fake")

    one = client.get("/api/v1/tours/tour_1").json()["tour"]
    assert one["file"]["expiresAt"] == "2026-12-07T04:45:00Z"
    assert one["file"]["url"].startswith(
        f"{BASE_URL}/media/files/tours/htl_cliff/tour_1.png?token="
    )
    assert (one["viewer"], one["hotelId"], one["file"]["sizeBytes"]) == (
        {"initialHeading": 0.0},
        "htl_cliff",
        1234,
    )
    fetched = client.get(one["file"]["url"].removeprefix(BASE_URL))
    assert (fetched.status_code, fetched.content) == (200, b"\x89PNG fake")
    # Without the token, or with someone else's, it isn't served.
    assert client.get("/media/files/tours/htl_cliff/tour_1.png").status_code == 404

    sample = client.get("/api/v1/tours/tour_3").json()["tour"]
    assert sample["file"] == {
        "url": f"{BASE_URL}/media/demo/sample-room.glb",
        "format": "image/png",
        "sizeBytes": 1234,
    }
    assert client.get("/media/demo/sample-room.glb").content == sample_room_glb()


def test_hidden_tours(client: TestClient, docs: MemoryDocuments) -> None:
    add_tours(
        docs,
        tour(id="tour_p", status=TourStatus.PENDING),
        tour(id="tour_h", hotel_id="htl_hidden"),
    )
    for tour_id in ("tour_p", "tour_h", "tour_nope"):
        assert client.get(f"/api/v1/tours/{tour_id}").status_code == 404


# The local file storage


def test_local_uploads(client: TestClient, files: LocalFileStorage) -> None:
    expires = NOW + timedelta(minutes=10)
    target = asyncio.run(files.upload_target("uploads/org1/up1", "image/png", 20, expires))
    url = "/media/" + target.url
    assert (
        client.put(url, content=b"12345", headers={"Content-Type": "image/jpeg"}).json()["error"][
            "code"
        ]
        == "invalid_request"
    )
    assert client.put(url, content=b"x" * 21, headers=target.headers).status_code == 413
    assert client.put(url, content=b"12345", headers=target.headers).status_code == 200
    assert asyncio.run(files.size("uploads/org1/up1")) == 5

    expired = asyncio.run(
        files.upload_target("uploads/org1/up2", "image/png", 20, expires - timedelta(hours=1))
    )
    assert (
        client.put("/media/" + expired.url, content=b"1", headers=expired.headers).status_code
        == 403
    )
    assert client.put("/media/files/upload/forged.123", content=b"1").status_code == 403

    asyncio.run(files.copy("uploads/org1/up1", "published/hotels/h/a.png"))
    assert client.get("/media/files/published/hotels/h/a.png").content == b"12345"
    assert client.get("/media/files/uploads/org1/up1").status_code == 404
    with pytest.raises(ValueError):
        files.file("../outside")
