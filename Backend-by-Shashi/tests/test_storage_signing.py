"""How Firebase Storage links are signed: with a key file's key, or through IAM."""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from app.integrations.storage.firebase import FirebaseFileStorage


class FakeBlob:
    def __init__(self, calls: list[dict[str, Any]]) -> None:
        self.calls = calls

    def generate_signed_url(self, **options: Any) -> str:
        self.calls.append(options)
        return "https://signed.example/x"


def storage(credentials: Any) -> tuple[FirebaseFileStorage, list[dict[str, Any]]]:
    calls: list[dict[str, Any]] = []
    bucket = SimpleNamespace(
        client=SimpleNamespace(_credentials=credentials),
        blob=lambda path: FakeBlob(calls),
        name="bucket",
    )
    return FirebaseFileStorage(bucket), calls


EXPIRES = datetime(2026, 12, 7, 5, tzinfo=UTC)


async def test_a_key_file_signs_links_itself() -> None:
    files, calls = storage(SimpleNamespace(signer=object()))
    assert await files.private_link("tours/a.glb", EXPIRES) == "https://signed.example/x"
    assert calls == [{"version": "v4", "expiration": EXPIRES, "method": "GET"}]


async def test_without_a_key_links_are_signed_through_iam() -> None:
    refreshed = []

    class ServerIdentity:
        service_account_email = "api@project.iam.gserviceaccount.com"
        token = None
        valid = False

        def refresh(self, request: Any) -> None:
            refreshed.append(request)
            self.token, self.valid = "access-token", True

    files, calls = storage(ServerIdentity())
    target = await files.upload_target("uploads/o/u", "image/png", 10, EXPIRES)
    assert target.headers == {"Content-Type": "image/png"}
    assert len(refreshed) == 1
    assert calls[0]["service_account_email"] == "api@project.iam.gserviceaccount.com"
    assert calls[0]["access_token"] == "access-token"
    assert calls[0]["method"] == "PUT" and calls[0]["content_type"] == "image/png"
