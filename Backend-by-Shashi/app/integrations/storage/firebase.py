"""Files in Firebase Storage (FILE_STORAGE=firebase), the bucket of the Firebase project.

Upload and private links are V4 signed URLs. With a key file (FIREBASE_CREDENTIALS_FILE)
the key signs them. Without one, as on Cloud Run, Google signs them through IAM: the
service account then needs the Service Account Token Creator role on itself. Files
under `published/` are public through the rule in `firebase/storage.rules`. Not yet
tried against a real bucket: the Storage emulator can't sign links.
"""

from datetime import datetime
from typing import Any
from urllib.parse import quote

from starlette.concurrency import run_in_threadpool

from app.integrations.storage.files import UploadTarget


class FirebaseFileStorage:
    def __init__(self, bucket: Any) -> None:
        # A google.cloud.storage Bucket (firebase_admin.storage.bucket()).
        self._bucket = bucket

    def _signing(self) -> dict[str, Any]:
        """How to sign: with the key file's own key, or else through IAM using the
        server's identity and a fresh access token. Blocking; run in a thread."""
        credentials = self._bucket.client._credentials
        if getattr(credentials, "signer", None) is not None:
            return {}
        from google.auth.transport.requests import Request

        if not credentials.valid:
            credentials.refresh(Request())
        return {
            "service_account_email": credentials.service_account_email,
            "access_token": credentials.token,
        }

    def _signed_url(self, path: str, **options: Any) -> str:
        blob = self._bucket.blob(path)
        url: str = blob.generate_signed_url(version="v4", **options, **self._signing())
        return url

    async def upload_target(
        self, path: str, content_type: str, max_bytes: int, expires_at: datetime
    ) -> UploadTarget:
        url = await run_in_threadpool(
            self._signed_url, path, expiration=expires_at, method="PUT", content_type=content_type
        )
        # The size is checked when the upload is completed.
        return UploadTarget(url=url, headers={"Content-Type": content_type})

    async def size(self, path: str) -> int | None:
        blob = await run_in_threadpool(self._bucket.get_blob, path)
        return int(blob.size) if blob is not None else None

    async def read_head(self, path: str, max_bytes: int) -> bytes:
        blob = self._bucket.blob(path)
        data: bytes = await run_in_threadpool(blob.download_as_bytes, start=0, end=max_bytes - 1)
        return data

    async def copy(self, source: str, target: str) -> None:
        blob = self._bucket.blob(source)
        await run_in_threadpool(self._bucket.copy_blob, blob, self._bucket, target)

    async def delete(self, path: str) -> None:
        blob = self._bucket.blob(path)
        exists = await run_in_threadpool(blob.exists)
        if exists:
            await run_in_threadpool(blob.delete)

    def public_link(self, path: str) -> str:
        return (
            f"https://firebasestorage.googleapis.com/v0/b/{self._bucket.name}/o/"
            f"{quote(path, safe='')}?alt=media"
        )

    async def private_link(self, path: str, expires_at: datetime) -> str:
        return await run_in_threadpool(self._signed_url, path, expiration=expires_at, method="GET")
