"""Where uploaded files live, behind one interface: Firebase Storage (`firebase.py`) or
a folder on this machine (`local.py`, for development; refused in production).

Paths:

- `uploads/{orgId}/{uploadId}`: what a supplier uploaded; private until approved
- `published/hotels/{hotelId}/...`: approved hotel and room photos and tour posters;
  anyone can read them, and they never change once written
- `tours/{hotelId}/{tourId}.{ext}`: approved 360° photos and 3D models; read through
  short-lived links

The app uploads straight to storage with a short-lived upload link, so large files
never pass through this server.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class UploadTarget:
    # Absolute, or a path under /media that the router makes absolute.
    url: str
    method: str = "PUT"
    headers: dict[str, str] = field(default_factory=dict)


class FileStorage(Protocol):
    async def upload_target(
        self, path: str, content_type: str, max_bytes: int, expires_at: datetime
    ) -> UploadTarget: ...

    async def size(self, path: str) -> int | None:
        """The file's size, or None if it doesn't exist."""
        ...

    async def read_head(self, path: str, max_bytes: int) -> bytes:
        """The first `max_bytes` of the file."""
        ...

    async def copy(self, source: str, target: str) -> None: ...

    async def delete(self, path: str) -> None: ...

    def public_link(self, path: str) -> str:
        """For files under `published/`: an absolute URL, or a path under /media."""
        ...

    async def private_link(self, path: str, expires_at: datetime) -> str:
        """A link that stops working at `expires_at`; absolute, or under /media."""
        ...
