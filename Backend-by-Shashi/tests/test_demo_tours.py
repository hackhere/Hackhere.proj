"""The demo hotels' 360° photos and 3D rooms: every file is there and usable, each
tour belongs to a real demo hotel and room, and loading the demo shows them."""

import asyncio
import json
import struct
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.documents import MemoryDocuments
from app.demo.seed import demo_tours, seed_demo
from app.demo.tour_scenes import DEMO_TOURS, MODELS, PANORAMAS, RETIRED_TOURS, TOURS_DIR
from app.features.hotel_details.repository import load_catalogue
from app.features.tours.repository import get_tour, tour_path
from app.main import app


def jpeg_size(data: bytes) -> tuple[int, int]:
    """Width and height from a JPEG's frame header."""
    assert data[:2] == bytes([0xFF, 0xD8]), "not a JPEG"
    at = 2
    while at < len(data):
        marker, length = data[at + 1], struct.unpack_from(">H", data, at + 2)[0]
        if marker in (0xC0, 0xC1, 0xC2):  # baseline, extended, progressive
            height, width = struct.unpack_from(">HH", data, at + 5)
            return width, height
        at += 2 + length
    raise AssertionError("no frame header")


@pytest.fixture
def demo_client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def test_tests_never_use_the_real_services() -> None:
    # tests/__init__.py outranks a developer's .env, which may name the real project.
    assert (settings.data_store, settings.auth_provider) == ("memory", "memory")
    assert (settings.file_storage, settings.payment_provider) == ("local", "mock")


def test_every_tour_belongs_to_a_demo_hotel_and_room() -> None:
    hotels = {hotel.id: hotel for hotel in load_catalogue().list_hotels()}
    assert len({tour.id for tour in DEMO_TOURS}) == len(DEMO_TOURS)
    for tour in DEMO_TOURS:
        assert tour.hotel_id in hotels, tour.id
        if tour.room_id is not None:
            assert tour.room_id in {room.id for room in hotels[tour.hotel_id].rooms}, tour.id
        assert tour.scene in PANORAMAS or tour.scene in MODELS, tour.id
    # Every hotel has something to look around in.
    assert {tour.hotel_id for tour in DEMO_TOURS} == set(hotels)


def test_panoramas_are_two_to_one_with_posters() -> None:
    for scene in PANORAMAS:
        width, height = jpeg_size((TOURS_DIR / f"{scene}.jpg").read_bytes())
        assert width == 2 * height, scene
        assert jpeg_size((TOURS_DIR / f"{scene}-poster.jpg").read_bytes()) == (1280, 800)


def test_rooms_are_plain_glb_that_any_viewer_opens() -> None:
    for name in MODELS:
        data = (TOURS_DIR / f"{name}.glb").read_bytes()
        magic, version, length = struct.unpack_from("<4sII", data)
        assert (magic, version, length) == (b"glTF", 2, len(data)), name
        json_length, kind = struct.unpack_from("<I4s", data, 12)
        assert kind == b"JSON"
        gltf = json.loads(data[20 : 20 + json_length])
        # Nothing that needs a decoder fetched at view time (Draco, meshopt).
        assert "extensionsRequired" not in gltf, name
        assert {image["mimeType"] for image in gltf["images"]} <= {"image/jpeg", "image/png"}
        assert len(data) < 5_000_000, f"{name} is too big for a phone"
        assert (TOURS_DIR / f"{name}-poster.jpg").is_file()


def test_loading_the_demo_shows_the_tours(demo_client: TestClient) -> None:
    docs = MemoryDocuments()

    async def load() -> None:
        await docs.set(tour_path(RETIRED_TOURS[0]), {"id": RETIRED_TOURS[0]})
        await seed_demo(docs)
        assert await get_tour(docs, RETIRED_TOURS[0]) is None
        saved = await get_tour(docs, "tour_palmera_cliff_lounge_suite")
        assert saved is not None and saved.sample and saved.kind == "model"

    asyncio.run(load())
    records = {tour.id: tour for tour in demo_tours()}
    beach = records["tour_sandbar_bay_secluded_beach"]
    assert (beach.file, beach.initial_heading) == ("demo/tours/secluded_beach.jpg", -10)
    assert beach.size_bytes == (TOURS_DIR / "secluded_beach.jpg").stat().st_size


def test_the_demo_app_lists_and_serves_tours(demo_client: TestClient) -> None:
    hotel = demo_client.get("/api/v1/hotels/htl_palmera_cliff").json()["hotel"]
    assert (hotel["has360"], hotel["has3d"]) == (True, True)
    cards = demo_client.get("/api/v1/hotels/htl_palmera_cliff/tours").json()["tours"]
    assert {card["kind"] for card in cards} == {"panorama", "model"}
    assert all(card["sample"] for card in cards)
    model = next(card for card in cards if card["kind"] == "model")
    tour = demo_client.get(f"/api/v1/tours/{model['id']}").json()["tour"]
    assert tour["file"]["format"] == "model/gltf-binary"
    assert "expiresAt" not in tour["file"]  # demo files don't expire
    for url in (tour["file"]["url"], tour["posterUrl"]):
        response = demo_client.get(url.removeprefix("http://127.0.0.1:8000"))
        assert response.status_code == 200, url
    glb = demo_client.get(tour["file"]["url"].removeprefix("http://127.0.0.1:8000"))
    assert glb.headers["content-type"] == "model/gltf-binary"
    assert glb.content[:4] == b"glTF"


@pytest.mark.parametrize(
    "name", ["nope.jpg", "hotel_room.png", "..%2F..%2Fseed.py", "HOTEL_ROOM.jpg", "x.glb.jpg"]
)
def test_only_tour_files_are_served(demo_client: TestClient, name: str) -> None:
    assert demo_client.get(f"/media/demo/tours/{name}").status_code == 404
