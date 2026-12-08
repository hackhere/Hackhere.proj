"""Made-up sample tour files for the demo hotels, generated on request: a 360° photo
(a sky, a horizon and a floor; equirectangular, 2:1) and a 3D model of a plain box
room (GLB). They are examples for trying the viewers, never a real room: their tours
are marked `sample`.
"""

import json
import struct
import zlib
from functools import lru_cache

from app.demo.images import _chunk

PANORAMA_WIDTH, PANORAMA_HEIGHT = 2048, 1024


@lru_cache(maxsize=1)
def sample_panorama_png() -> bytes:
    sky, horizon, floor = (120, 170, 230), (235, 225, 205), (150, 120, 95)
    rows = []
    for y in range(PANORAMA_HEIGHT):
        t = y / (PANORAMA_HEIGHT - 1)
        a, b, k = (sky, horizon, t * 2) if t < 0.5 else (horizon, floor, (t - 0.5) * 2)
        pixel = bytes(round(x + (z - x) * k) for x, z in zip(a, b, strict=True))
        rows.append(b"\x00" + pixel * PANORAMA_WIDTH)
    header = struct.pack(">IIBBBBB", PANORAMA_WIDTH, PANORAMA_HEIGHT, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
        + _chunk(b"IEND", b"")
    )


def _pad(data: bytes, filler: bytes) -> bytes:
    return data + filler * (-len(data) % 4)


@lru_cache(maxsize=1)
def sample_room_glb() -> bytes:
    """A 4 x 3 x 2.6 metre box, in glTF 2.0 binary form."""
    w, d, h = 2.0, 1.5, 2.6
    corners = [(x, y, z) for x in (-w, w) for y in (0.0, h) for z in (-d, d)]
    positions = b"".join(struct.pack("<3f", *c) for c in corners)
    faces = [
        (0, 1, 3, 0, 3, 2),
        (4, 6, 7, 4, 7, 5),
        (0, 4, 5, 0, 5, 1),
        (2, 3, 7, 2, 7, 6),
        (0, 2, 6, 0, 6, 4),
        (1, 5, 7, 1, 7, 3),
    ]
    indices = b"".join(struct.pack("<6H", *face) for face in faces)
    binary = _pad(positions + indices, b"\x00")
    description = {
        "asset": {"version": "2.0", "generator": "Travel Verse sample (not a real room)"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Sample room"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "materials": [
            {
                "doubleSided": True,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.85, 0.78, 0.68, 1],
                    "metallicFactor": 0,
                    "roughnessFactor": 0.9,
                },
            }
        ],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(positions), "target": 34962},
            {
                "buffer": 0,
                "byteOffset": len(positions),
                "byteLength": len(indices),
                "target": 34963,
            },
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": len(corners),
                "type": "VEC3",
                "min": [-w, 0, -d],
                "max": [w, h, d],
            },
            {"bufferView": 1, "componentType": 5123, "count": 36, "type": "SCALAR"},
        ],
    }
    json_chunk = _pad(json.dumps(description, separators=(",", ":")).encode(), b" ")
    chunks = (
        struct.pack("<II", len(json_chunk), 0x4E4F534A)
        + json_chunk
        + struct.pack("<II", len(binary), 0x004E4942)
        + binary
    )
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks
