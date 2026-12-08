"""Accounts, contract sections 5 and 6b, and refresh from the v0.4 proposal, section 4.
Run against the memory account store; the Firebase adapter has its own tests."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from app.core.rate_limit import Limit, RateLimiter
from app.features.authentication.identity import IdentityUnavailable
from app.features.authentication.memory import MemoryIdentity
from app.features.authentication.router import get_auth_limits
from app.features.authentication.service import AuthLimits
from app.main import app

ASHA = {
    "fullName": "Asha Raman",
    "email": "asha@example.com",
    "phone": "9876543210",
    "password": "travel2026",
}


def sign_up(client: TestClient, **changes: Any) -> Response:
    return client.post("/api/v1/auth/signup", json=ASHA | changes)


def log_in(client: TestClient, **body: Any) -> Response:
    return client.post("/api/v1/auth/login", json=body)


def bearer(response: Response) -> dict[str, str]:
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


def error(response: Response) -> dict[str, Any]:
    body: dict[str, Any] = response.json()["error"]
    return body


# Sign-up


def test_sign_up_logs_the_new_user_in(client: TestClient) -> None:
    response = sign_up(client, email="  Asha@Example.com ")
    assert response.status_code == 201
    body = response.json()
    assert body["expiresIn"] == 3600
    assert body["accessToken"] and body["refreshToken"]
    assert body["user"] == {
        "id": body["user"]["id"],
        "fullName": "Asha Raman",
        "email": "asha@example.com",  # trimmed and lower-cased
        "phone": "9876543210",
    }
    assert "password" not in response.text and "travel2026" not in response.text
    me = client.get("/api/v1/me", headers=bearer(response))
    assert me.json() == {"user": body["user"]}


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"fullName": "   "}, "fullName"),
        ({"email": "not-an-email"}, "email"),
        ({"phone": "5876543210"}, "phone"),
        ({"phone": "98765"}, "phone"),
        ({"password": "short1"}, "password"),
        ({"password": "onlyletters"}, "password"),
        ({"password": "1234567890"}, "password"),
    ],
)
def test_sign_up_rules(client: TestClient, changes: dict[str, str], field: str) -> None:
    response = sign_up(client, **changes)
    assert response.status_code == 400
    assert error(response)["code"] == "invalid_request"
    assert error(response)["field"] == field


def test_email_and_phone_taken(client: TestClient) -> None:
    sign_up(client)
    taken = sign_up(client, email="ASHA@example.com", phone="9000000000")
    assert taken.status_code == 409
    assert error(taken) == {
        "code": "email_taken",
        "message": "An account already uses this email.",
        "field": "email",
    }
    taken = sign_up(client, email="other@example.com")
    assert (taken.status_code, error(taken)["code"], error(taken)["field"]) == (
        409,
        "phone_taken",
        "phone",
    )


# Login


def test_log_in_with_email_or_phone(client: TestClient) -> None:
    user = sign_up(client).json()["user"]
    by_email = log_in(client, email="asha@example.com", password="travel2026")
    by_phone = log_in(client, phone="9876543210", password="travel2026")
    assert by_email.status_code == by_phone.status_code == 200
    assert by_email.json()["user"] == by_phone.json()["user"] == user


@pytest.mark.parametrize(
    "body",
    [
        {"email": "asha@example.com", "password": "wrong-pass1"},
        {"email": "nobody@example.com", "password": "travel2026"},
        {"phone": "9000000000", "password": "travel2026"},
    ],
)
def test_wrong_login_gives_one_answer(client: TestClient, body: dict[str, str]) -> None:
    sign_up(client)
    response = log_in(client, **body)
    assert response.status_code == 401
    assert error(response) == {
        "code": "invalid_credentials",
        "message": "The email, phone number or password is wrong.",
    }


@pytest.mark.parametrize(
    "body",
    [
        {"password": "travel2026"},
        {"email": "asha@example.com", "phone": "9876543210", "password": "travel2026"},
        {"email": "asha@example.com", "password": ""},
    ],
)
def test_login_request_rules(client: TestClient, body: dict[str, str]) -> None:
    assert log_in(client, **body).status_code == 400


def test_too_many_logins_for_one_account(client: TestClient) -> None:
    sign_up(client)
    for _ in range(10):
        log_in(client, email="asha@example.com", password="wrong-pass1")
    response = log_in(client, email="asha@example.com", password="travel2026")
    assert response.status_code == 429
    assert error(response)["code"] == "too_many_attempts"
    assert error(response)["retryAfter"] > 0
    # Another account isn't affected.
    assert log_in(client, email="b@example.com", password="x").status_code == 401


# Password reset


@pytest.mark.parametrize(
    "body",
    [
        {"email": "asha@example.com"},
        {"phone": "9876543210"},
        {"email": "nobody@example.com"},
        {"phone": "9000000000"},
    ],
)
def test_reset_always_answers_202(
    client: TestClient, identity: MemoryIdentity, body: dict[str, str]
) -> None:
    sign_up(client)
    response = client.post("/api/v1/auth/password-reset", json=body)
    assert response.status_code == 202
    assert response.content == b""
    known = body.get("email") == "asha@example.com" or body.get("phone") == "9876543210"
    assert identity.password_resets == (["asha@example.com"] if known else [])


def test_too_many_resets(client: TestClient) -> None:
    one_a_hour = RateLimiter((Limit(1, 3600),), "Slow down.")
    limits = AuthLimits(**{**AuthLimits.default().__dict__, "reset_account": one_a_hour})
    app.dependency_overrides[get_auth_limits] = lambda: limits
    assert client.post("/api/v1/auth/password-reset", json={"email": "a@b.co"}).status_code == 202
    response = client.post("/api/v1/auth/password-reset", json={"email": "a@b.co"})
    assert response.status_code == 429
    assert response.headers["Retry-After"]


# Refresh


def test_refresh_gives_new_tokens_once(client: TestClient) -> None:
    first = sign_up(client).json()
    response = client.post("/api/v1/auth/refresh", json={"refreshToken": first["refreshToken"]})
    assert response.status_code == 200
    second = response.json()
    assert set(second) == {"accessToken", "expiresIn", "refreshToken"}
    assert second["refreshToken"] != first["refreshToken"]
    me = client.get("/api/v1/me", headers={"Authorization": f"Bearer {second['accessToken']}"})
    assert me.status_code == 200
    # The memory store hands out a new refresh token each time and retires the old one.
    reused = client.post("/api/v1/auth/refresh", json={"refreshToken": first["refreshToken"]})
    assert reused.status_code == 401
    assert error(reused)["code"] == "unauthorized"


# Tokens


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer nonsense"}, {"Authorization": "Basic abc"}],
)
def test_bad_tokens_are_401(client: TestClient, headers: dict[str, str]) -> None:
    for method in ("GET", "PATCH", "DELETE"):
        response = client.request(method, "/api/v1/me", headers=headers)
        assert response.status_code == 401
        assert error(response)["code"] == "unauthorized"


def test_expired_token_is_401(client: TestClient, identity: MemoryIdentity) -> None:
    clock = [1000.0]
    identity._clock = lambda: clock[0]
    headers = bearer(sign_up(client))
    clock[0] += 3600
    assert client.get("/api/v1/me", headers=headers).status_code == 401


def test_account_store_down_is_503(client: TestClient, identity: MemoryIdentity) -> None:
    headers = bearer(sign_up(client))

    async def broken(token: str) -> Any:
        raise IdentityUnavailable

    identity.verify = broken  # type: ignore[method-assign, assignment]
    response = client.get("/api/v1/me", headers=headers)
    assert response.status_code == 503
    assert error(response)["code"] == "service_unavailable"


# Profile


def test_edit_profile(client: TestClient) -> None:
    headers = bearer(sign_up(client))
    response = client.patch(
        "/api/v1/me", headers=headers, json={"fullName": " Asha R ", "phone": "9123456789"}
    )
    assert response.status_code == 200
    assert response.json()["user"]["fullName"] == "Asha R"
    assert response.json()["user"]["phone"] == "9123456789"
    assert response.json()["user"]["email"] == "asha@example.com"
    # Login by the new number works.
    assert log_in(client, phone="9123456789", password="travel2026").status_code == 200


def test_edit_profile_rules(client: TestClient) -> None:
    headers = bearer(sign_up(client))
    sign_up(client, email="b@example.com", phone="9000000000")
    taken = client.patch(
        "/api/v1/me", headers=headers, json={"fullName": "Asha", "phone": "9000000000"}
    )
    assert (taken.status_code, error(taken)["code"], error(taken)["field"]) == (
        409,
        "phone_taken",
        "phone",
    )
    # Keeping your own number is fine.
    same = client.patch(
        "/api/v1/me", headers=headers, json={"fullName": "Asha", "phone": "9876543210"}
    )
    assert same.status_code == 200
    bad = client.patch("/api/v1/me", headers=headers, json={"fullName": "", "phone": "9876543210"})
    assert (bad.status_code, error(bad)["field"]) == (400, "fullName")


def test_delete_account(client: TestClient) -> None:
    signed_up = sign_up(client)
    headers = bearer(signed_up)
    response = client.delete("/api/v1/me", headers=headers)
    assert response.status_code == 204
    assert response.content == b""
    # The old login and refresh tokens stop working, and so does the password.
    assert client.get("/api/v1/me", headers=headers).status_code == 401
    refresh = {"refreshToken": signed_up.json()["refreshToken"]}
    assert client.post("/api/v1/auth/refresh", json=refresh).status_code == 401
    assert log_in(client, email="asha@example.com", password="travel2026").status_code == 401
    # The email and phone can be used again.
    assert sign_up(client).status_code == 201
