"""Placeholder pictures for the demo hotels, generated on request, and the demo
tours' files (app/demo/tours).

Each name gets its own two-colour gradient, so cards look different from each
other. They are plainly placeholders: no real hotel photos and no licensing
questions. Real photos replace them when hotels upload their own.
"""

import colorsys
import hashlib
import re
import struct
import zlib
from functools import lru_cache

from fastapi import APIRouter, Response
from fastapi.responses import FileResponse

from app.core.errors import not_found

WIDTH, HEIGHT = 1200, 800
NAME = re.compile(r"^[a-z0-9_-]{1,80}$")

router = APIRouter(include_in_schema=False)


def _colours(name: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    digest = hashlib.sha256(name.encode()).digest()
    hue = digest[0] / 255
    top = colorsys.hls_to_rgb(hue, 0.72, 0.45)
    bottom = colorsys.hls_to_rgb((hue + 0.08) % 1, 0.38, 0.5)
    return (
        (round(top[0] * 255), round(top[1] * 255), round(top[2] * 255)),
        (round(bottom[0] * 255), round(bottom[1] * 255), round(bottom[2] * 255)),
    )


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


@lru_cache(maxsize=128)
def gradient_png(name: str) -> bytes:
    """A WIDTH x HEIGHT PNG fading from top to bottom between two colours."""
    top, bottom = _colours(name)
    rows = []
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        pixel = bytes(round(a + (b - a) * t) for a, b in zip(top, bottom, strict=True))
        rows.append(b"\x00" + pixel * WIDTH)
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
        + _chunk(b"IEND", b"")
    )


@router.get("/media/demo/{name}.png")
def demo_image(name: str) -> Response:
    if not NAME.match(name):
        raise not_found("No such image.")
    if name == "sample-panorama":
        from app.demo.samples import sample_panorama_png

        picture = sample_panorama_png()
    else:
        picture = gradient_png(name)
    return Response(
        picture,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/media/demo/sample-room.glb")
def demo_model() -> Response:
    from app.demo.samples import sample_room_glb

    return Response(
        sample_room_glb(),
        media_type="model/gltf-binary",
        headers={"Cache-Control": "public, max-age=86400"},
    )


TOUR_FILE = re.compile(r"^[a-z0-9_-]{1,80}\.(jpg|glb)$")
TOUR_TYPES = {"jpg": "image/jpeg", "glb": "model/gltf-binary"}


@router.get("/media/demo/tours/{file_name}")
def demo_tour_file(file_name: str) -> FileResponse:
    """The demo hotels' 360° photos, 3D rooms and their posters (app/demo/tours)."""
    from app.demo.tour_scenes import TOURS_DIR

    match = TOUR_FILE.match(file_name)
    path = TOURS_DIR / file_name
    if match is None or not path.is_file():
        raise not_found("No such file.")
    return FileResponse(
        path,
        media_type=TOUR_TYPES[match.group(1)],
        headers={"Cache-Control": "public, max-age=86400"},
    )
