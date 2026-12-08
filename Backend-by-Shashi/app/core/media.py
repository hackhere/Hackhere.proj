"""What an uploaded file really is, read from its bytes, never from its name or the
type the uploader claimed.

Understands JPEG, PNG and WebP pictures (type and size in pixels) and GLB 3D models
(the binary glTF 2.0 container). Anything else is refused.
"""

import json
import struct
from dataclasses import dataclass
from typing import Literal

Kind = Literal["photo", "panorama", "model"]

MB = 1024 * 1024
MAX_BYTES: dict[Kind, int] = {"photo": 10 * MB, "panorama": 30 * MB, "model": 50 * MB}
# Enough of the start of a file to find a picture's size or a model's description.
HEAD_BYTES = 512 * 1024

CONTENT_TYPES: dict[Kind, tuple[str, ...]] = {
    "photo": ("image/jpeg", "image/png", "image/webp"),
    "panorama": ("image/jpeg", "image/png"),
    "model": ("model/gltf-binary",),
}
EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "model/gltf-binary": "glb",
}


class InvalidFile(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class FileInfo:
    content_type: str
    width: int | None = None
    height: int | None = None


def _png(data: bytes) -> FileInfo:
    if len(data) < 24 or data[12:16] != b"IHDR":
        raise InvalidFile("This PNG file is damaged.")
    width, height = struct.unpack(">II", data[16:24])
    return FileInfo("image/png", width, height)


# JPEG markers that carry the picture size (start of frame), except DHT, JPG and DAC.
_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def _jpeg(data: bytes) -> FileInfo:
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise InvalidFile("This JPEG file is damaged.")
        marker = data[i + 1]
        if marker == 0xFF:  # padding
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:  # markers without a length
            i += 2
            continue
        (length,) = struct.unpack(">H", data[i + 2 : i + 4])
        if marker in _SOF:
            if i + 9 > len(data):
                break
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return FileInfo("image/jpeg", width, height)
        i += 2 + length
    raise InvalidFile("This JPEG's size couldn't be read.")


def _webp(data: bytes) -> FileInfo:
    chunk = data[12:16]
    if chunk == b"VP8 " and len(data) >= 30:
        width, height = struct.unpack("<HH", data[26:30])
        return FileInfo("image/webp", width & 0x3FFF, height & 0x3FFF)
    if chunk == b"VP8L" and len(data) >= 25:
        bits = int.from_bytes(data[21:25], "little")
        return FileInfo("image/webp", (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    if chunk == b"VP8X" and len(data) >= 30:
        width = int.from_bytes(data[24:27], "little") + 1
        height = int.from_bytes(data[27:30], "little") + 1
        return FileInfo("image/webp", width, height)
    raise InvalidFile("This WebP file is damaged.")


_JSON_CHUNK = 0x4E4F534A


def _glb(data: bytes, size: int) -> FileInfo:
    if len(data) < 20:
        raise InvalidFile("This GLB file is damaged.")
    _, version, length = struct.unpack("<4sII", data[:12])
    if version != 2:
        raise InvalidFile("Only glTF 2.0 models (GLB) are accepted.")
    if length != size:
        raise InvalidFile("This GLB file is incomplete.")
    chunk_length, chunk_type = struct.unpack("<II", data[12:20])
    if chunk_type != _JSON_CHUNK or 20 + chunk_length > len(data):
        raise InvalidFile("This GLB file is damaged.")
    try:
        description = json.loads(data[20 : 20 + chunk_length])
    except ValueError as exc:
        raise InvalidFile("This GLB file is damaged.") from exc
    if not str(description.get("asset", {}).get("version", "")).startswith("2"):
        raise InvalidFile("Only glTF 2.0 models (GLB) are accepted.")
    return FileInfo("model/gltf-binary")


def inspect(head: bytes, size: int) -> FileInfo:
    """`head` is the start of the file (at least HEAD_BYTES, or all of it)."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return _png(head)
    if head.startswith(b"\xff\xd8\xff"):
        return _jpeg(head)
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return _webp(head)
    if head[:4] == b"glTF":
        return _glb(head, size)
    raise InvalidFile("This file type isn't accepted.")


def check(kind: Kind, head: bytes, size: int) -> FileInfo:
    """The file's details if it suits `kind`; raises InvalidFile with the reason."""
    if size > MAX_BYTES[kind]:
        raise InvalidFile(f"This file is over {MAX_BYTES[kind] // MB} MB.")
    if size == 0:
        raise InvalidFile("This file is empty.")
    info = inspect(head, size)
    if info.content_type not in CONTENT_TYPES[kind]:
        raise InvalidFile(f"A {kind} can't be a {EXTENSIONS[info.content_type].upper()} file.")
    width, height = info.width or 0, info.height or 0
    if kind == "photo" and (width < 1200 or width <= height):
        raise InvalidFile("Photos must be landscape and at least 1200 pixels wide.")
    if kind == "panorama" and (abs(width - 2 * height) > 1 or width < 2048):
        raise InvalidFile("360° photos must be twice as wide as tall, at least 2048 wide.")
    return info
