"""The Firebase account adapter, with Firebase replaced: REST calls go to a fake
transport and Admin SDK calls to fake functions. No network, no Firebase project."""

import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, cast

import firebase_admin
import httpx
import pytest
from firebase_admin import auth

from app.features.authentication.identity import (
    Account,
    EmailTaken,
    IdentityUnavailable,
    InvalidCredentials,
    InvalidToken,
    PhoneTaken,
    TooManyAttempts,
)
from app.integrations.firebase.auth import FirebaseIdentity

FAKE_APP = cast(firebase_admin.App, object())


def firebase(
    handler: Callable[[httpx.Request], httpx.Response], emulator_host: str | None = None
) -> FirebaseIdentity:
    return FirebaseIdentity(
        app=FAKE_APP,
        web_api_key="web-key",
        emulator_host=emulator_host,
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


def rest_error(reason: str) -> httpx.Response:
    return httpx.Response(400, json={"error": {"code": 400, "message": reason}})


def no_rest(request: httpx.Request) -> httpx.Response:
    raise AssertionError("no REST call expected")


# REST: passwords, refresh and reset emails


async def test_sign_in() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"localId": "uid1", "idToken": "id", "expiresIn": "3600", "refreshToken": "rt"},
        )

    session = await firebase(handler).sign_in("asha@example.com", "travel2026")
    assert (session.uid, session.access_token, session.expires_in, session.refresh_token) == (
        "uid1",
        "id",
        3600,
        "rt",
    )
    [request] = seen
    assert str(request.url) == (
        "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=web-key"
    )
    assert json.loads(request.content) == {
        "email": "asha@example.com",
        "password": "travel2026",
        "returnSecureToken": True,
    }


@pytest.mark.parametrize(
    ("reason", "raised"),
    [
        ("INVALID_LOGIN_CREDENTIALS", InvalidCredentials),
        ("EMAIL_NOT_FOUND", InvalidCredentials),
        ("INVALID_PASSWORD", InvalidCredentials),
        ("USER_DISABLED", InvalidCredentials),
        ("TOO_MANY_ATTEMPTS_TRY_LATER : Access disabled for now.", TooManyAttempts),
        ("API key not valid. Please pass a valid API key.", IdentityUnavailable),
        ("OPERATION_NOT_ALLOWED", IdentityUnavailable),
    ],
)
async def test_sign_in_failures(reason: str, raised: type[Exception]) -> None:
    with pytest.raises(raised):
        await firebase(lambda _: rest_error(reason)).sign_in("a@b.co", "x")


async def test_unreachable_firebase() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    with pytest.raises(IdentityUnavailable):
        await firebase(handler).sign_in("a@b.co", "x")


async def test_refresh() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "user_id": "uid1",
                "id_token": "id2",
                "expires_in": "3600",
                "refresh_token": "r2",
            },
        )

    session = await firebase(handler).refresh("r1")
    assert (session.access_token, session.refresh_token) == ("id2", "r2")
    [request] = seen
    assert str(request.url) == "https://securetoken.googleapis.com/v1/token?key=web-key"
    assert request.content == b"grant_type=refresh_token&refresh_token=r1"


@pytest.mark.parametrize("reason", ["TOKEN_EXPIRED", "USER_NOT_FOUND", "INVALID_REFRESH_TOKEN"])
async def test_refresh_refused(reason: str) -> None:
    with pytest.raises(InvalidToken):
        await firebase(lambda _: rest_error(reason)).refresh("r1")


async def test_reset_email_and_unknown_account() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if body["email"] == "nobody@example.com":
            return rest_error("EMAIL_NOT_FOUND")
        return httpx.Response(200, json={"email": body["email"]})

    identity = firebase(handler)
    await identity.send_password_reset("asha@example.com")
    await identity.send_password_reset("nobody@example.com")  # no error: nothing revealed
    assert seen[0] == {"requestType": "PASSWORD_RESET", "email": "asha@example.com"}


async def test_emulator_addresses() -> None:
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(
            200,
            json={"user_id": "u", "id_token": "i", "expires_in": "1", "refresh_token": "r"},
        )

    await firebase(handler, emulator_host="127.0.0.1:9099").refresh("r")
    assert urls == ["http://127.0.0.1:9099/securetoken.googleapis.com/v1/token?key=web-key"]


# Admin SDK: accounts and token checks


def user_record(**fields: Any) -> Any:
    defaults = {
        "uid": "uid1",
        "display_name": "Asha Raman",
        "email": "asha@example.com",
        "phone_number": "+919876543210",
    }
    return SimpleNamespace(**(defaults | fields))


async def test_create_account(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def create_user(**kwargs: Any) -> Any:
        calls.append(kwargs)
        return user_record()

    monkeypatch.setattr(auth, "create_user", create_user)
    account = await firebase(no_rest).create_account(
        full_name="Asha Raman", email="asha@example.com", phone="9876543210", password="pw"
    )
    assert account == Account("uid1", "Asha Raman", "asha@example.com", "9876543210")
    assert calls == [
        {
            "app": FAKE_APP,
            "display_name": "Asha Raman",
            "email": "asha@example.com",
            "phone_number": "+919876543210",
            "password": "pw",
        }
    ]


@pytest.mark.parametrize(
    ("error", "raised"),
    [
        (auth.EmailAlreadyExistsError("taken", None, None), EmailTaken),
        (auth.PhoneNumberAlreadyExistsError("taken", None, None), PhoneTaken),
    ],
)
async def test_create_account_taken(
    monkeypatch: pytest.MonkeyPatch, error: Exception, raised: type[Exception]
) -> None:
    def create_user(**kwargs: Any) -> Any:
        raise error

    monkeypatch.setattr(auth, "create_user", create_user)
    with pytest.raises(raised):
        await firebase(no_rest).create_account(
            full_name="A", email="a@b.co", phone="9876543210", password="pw"
        )


async def test_find_email(monkeypatch: pytest.MonkeyPatch) -> None:
    def by_phone(phone: str, app: Any) -> Any:
        if phone == "+919876543210":
            return user_record()
        raise auth.UserNotFoundError("none")

    monkeypatch.setattr(auth, "get_user_by_phone_number", by_phone)
    identity = firebase(no_rest)
    assert await identity.find_email("9876543210") == "asha@example.com"
    assert await identity.find_email("9000000000") is None


async def test_update_and_delete(monkeypatch: pytest.MonkeyPatch) -> None:
    def update_user(uid: str, app: Any, **kwargs: Any) -> Any:
        if kwargs["phone_number"] == "+919000000000":
            raise auth.PhoneNumberAlreadyExistsError("taken", None, None)
        return user_record(display_name=kwargs["display_name"], phone_number=kwargs["phone_number"])

    def delete_user(uid: str, app: Any) -> None:
        raise auth.UserNotFoundError("already gone")

    monkeypatch.setattr(auth, "update_user", update_user)
    monkeypatch.setattr(auth, "delete_user", delete_user)
    identity = firebase(no_rest)
    account = await identity.update_account("uid1", full_name="Asha R", phone="9123456789")
    assert (account.full_name, account.phone) == ("Asha R", "9123456789")
    with pytest.raises(PhoneTaken):
        await identity.update_account("uid1", full_name="Asha", phone="9000000000")
    await identity.delete_account("uid1")  # already deleted is fine


async def test_verify_checks_revocation(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def verify_id_token(
        token: str, app: Any, check_revoked: bool, clock_skew_seconds: int
    ) -> dict[str, Any]:
        calls.append({"token": token, "check_revoked": check_revoked, "skew": clock_skew_seconds})
        if token == "revoked":
            raise auth.RevokedIdTokenError("revoked")
        if token == "deleted":
            raise auth.UserNotFoundError("gone")
        return {"uid": "uid1", "email": "asha@example.com", "roles": ["user", 7]}

    monkeypatch.setattr(auth, "verify_id_token", verify_id_token)
    identity = firebase(no_rest)
    owner = await identity.verify("good")
    assert (owner.uid, owner.email, owner.roles) == ("uid1", "asha@example.com", ["user", "7"])
    assert calls[0]["check_revoked"] is True
    # A few seconds' tolerance for a computer clock running behind Google's.
    assert calls[0]["skew"] == 10
    for token in ("revoked", "deleted"):
        with pytest.raises(InvalidToken):
            await identity.verify(token)


async def test_admin_failure_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def get_user(uid: str, app: Any) -> Any:
        raise auth.UnexpectedResponseError("boom")

    monkeypatch.setattr(auth, "get_user", get_user)
    with pytest.raises(IdentityUnavailable):
        await firebase(no_rest).get_account("uid1")
