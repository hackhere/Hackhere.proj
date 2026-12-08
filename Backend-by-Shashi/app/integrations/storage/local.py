"""Files in a folder on this machine, for development and tests (FILE_STORAGE=local).

Upload and download links are signed with FILE_URL_SECRET (HMAC-SHA256) and expire,
like Firebase Storage's signed links, and are served by this API at
`/media/files/...`. Refused in production: files on one machine's disk are lost when
the server moves.
"""

import base64
import hashlib
import hmac
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.core.errors import ApiError, not_found
from app.deps import get_file_storage, get_now
from app.integrations.storage.files import UploadTarget

MEDIA_PREFIX = "files/"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class LocalFileStorage:
    def __init__(self, root: Path, secret: str) -> None:
        self.root = root.resolve()
        self._secret = secret.encode()

    # Signed tokens

    def sign(self, claims: dict[str, Any]) -> str:
        body = _b64(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())
        mac = hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()
        return f"{body}.{mac}"

    def verify(self, token: str, action: str, now: datetime) -> dict[str, Any] | None:
        body, _, mac = token.partition(".")
        expected = hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()
        if not mac or not hmac.compare_digest(mac, expected):
            return None
        try:
            claims: dict[str, Any] = json.loads(_unb64(body))
        except ValueError:
            return None
        if claims.get("a") != action or claims.get("x", 0) < now.timestamp():
            return None
        return claims

    def file(self, path: str) -> Path:
        found = (self.root / path).resolve()
        if not found.is_relative_to(self.root):
            raise ValueError("path escapes the storage folder")
        return found

    # FileStorage

    async def upload_target(
        self, path: str, content_type: str, max_bytes: int, expires_at: datetime
    ) -> UploadTarget:
        token = self.sign(
            {
                "a": "put",
                "p": path,
                "t": content_type,
                "m": max_bytes,
                "x": int(expires_at.timestamp()),
            }
        )
        return UploadTarget(
            url=f"{MEDIA_PREFIX}upload/{token}", headers={"Content-Type": content_type}
        )

    async def size(self, path: str) -> int | None:
        found = self.file(path)
        return found.stat().st_size if found.is_file() else None

    async def read_head(self, path: str, max_bytes: int) -> bytes:
        def read() -> bytes:
            with self.file(path).open("rb") as handle:
                return handle.read(max_bytes)

        return await run_in_threadpool(read)

    async def copy(self, source: str, target: str) -> None:
        destination = self.file(target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        await run_in_threadpool(shutil.copyfile, self.file(source), destination)

    async def delete(self, path: str) -> None:
        self.file(path).unlink(missing_ok=True)

    def public_link(self, path: str) -> str:
        return MEDIA_PREFIX + path

    async def private_link(self, path: str, expires_at: datetime) -> str:
        token = self.sign({"a": "get", "p": path, "x": int(expires_at.timestamp())})
        return f"{MEDIA_PREFIX}{path}?token={token}"


# Serving the files (only mounted with FILE_STORAGE=local)

router = APIRouter(prefix="/media/files", include_in_schema=False)


def get_local_storage(storage: Annotated[Any, Depends(get_file_storage)]) -> LocalFileStorage:
    if not isinstance(storage, LocalFileStorage):
        raise not_found("No such file.")
    return storage


Local = Annotated[LocalFileStorage, Depends(get_local_storage)]


@router.put("/upload/{token}")
async def upload(
    token: str,
    request: Request,
    storage: Local,
    now: Annotated[datetime, Depends(get_now)],
    content_type: Annotated[str | None, Header()] = None,
) -> Response:
    claims = storage.verify(token, "put", now)
    if claims is None:
        raise ApiError(403, "forbidden", "This upload link is invalid or has expired.")
    if content_type != claims["t"]:
        raise ApiError(400, "invalid_request", f"Send Content-Type: {claims['t']}.")
    target = storage.file(claims["p"])
    target.parent.mkdir(parents=True, exist_ok=True)
    received = 0
    with target.open("wb") as handle:
        async for chunk in request.stream():
            received += len(chunk)
            if received > claims["m"]:
                handle.close()
                target.unlink(missing_ok=True)
                raise ApiError(413, "too_large", "This file is too large.")
            handle.write(chunk)
    return Response(status_code=200)


@router.get("/{path:path}")
async def download(
    path: str,
    storage: Local,
    now: Annotated[datetime, Depends(get_now)],
    token: str | None = None,
) -> FileResponse:
    if not path.startswith("published/"):
        claims = storage.verify(token or "", "get", now)
        if claims is None or claims["p"] != path:
            raise not_found("No such file.")
    try:
        found = storage.file(path)
    except ValueError as exc:
        raise not_found("No such file.") from exc
    if not found.is_file():
        raise not_found("No such file.")
    cache = "public, max-age=31536000, immutable" if path.startswith("published/") else "private"
    return FileResponse(found, headers={"Cache-Control": cache})
