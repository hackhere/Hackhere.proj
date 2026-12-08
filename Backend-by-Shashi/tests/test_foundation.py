"""M0: one error format, CORS for the web build, settings and demo pictures."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.deps import get_catalogue
from app.main import app


def test_unknown_path_uses_the_contract_error_body(client: TestClient) -> None:
    response = client.get("/api/v1/nowhere")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found"}}


def test_wrong_method_is_reported_in_the_same_format(client: TestClient) -> None:
    response = client.post("/api/v1/offers")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_bad_parameter_is_400_naming_the_field(client: TestClient) -> None:
    response = client.get("/api/v1/hotels/search", params={"checkIn": "soon"})
    assert response.status_code == 400
    body = response.json()["error"]
    assert body["code"] == "invalid_request"
    assert body["field"] == "checkIn"


def test_crash_is_500_without_internals(client: TestClient) -> None:
    def broken() -> None:
        raise RuntimeError("database password is hunter2")

    app.dependency_overrides[get_catalogue] = broken
    response = client.get("/api/v1/destinations")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "server_error"
    assert "hunter2" not in response.text


def test_missing_login_token_is_401_unauthorized(client: TestClient) -> None:
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("method", ["PATCH", "DELETE", "PUT"])
def test_cors_preflight_allows_the_web_app(client: TestClient, method: str) -> None:
    response = client.options(
        "/api/v1/offers",
        headers={
            "Origin": "http://localhost:8080",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "authorization,content-type,accept",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:8080"
    assert method in response.headers["access-control-allow-methods"]


def test_cors_refuses_other_origins(client: TestClient) -> None:
    response = client.options(
        "/api/v1/offers",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in response.headers


PRODUCTION: dict[str, Any] = {
    "app_env": "production",
    "demo_data": False,
    "public_base_url": "https://api.example.com/",
    "auth_provider": "firebase",
    "data_store": "firestore",
    "firebase_web_api_key": "key",
    "payment_provider": "razorpay",
    "razorpay_key_id": "rzp_live_x",
    "razorpay_key_secret": "secret",
    "razorpay_webhook_secret": "webhook-secret",
    "file_storage": "firebase",
    "firebase_storage_bucket": "travel-verse.firebasestorage.app",
}


def test_production_settings() -> None:
    settings = Settings(**PRODUCTION)
    assert settings.public_base_url == "https://api.example.com"


@pytest.mark.parametrize(
    "changes",
    [
        {"demo_data": True},
        {"public_base_url": None},
        {"auth_provider": "memory"},
        {"data_store": "memory"},
        {"firebase_web_api_key": None},
        {"payment_provider": "mock"},
        {"razorpay_webhook_secret": None},
        {"file_storage": "local"},
        {"firebase_storage_bucket": None},
    ],
)
def test_production_refuses_development_settings(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Settings(**(PRODUCTION | changes))


def test_demo_pictures_are_png(client: TestClient) -> None:
    response = client.get("/media/demo/htl_cliff-1.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_demo_picture_names_are_checked(client: TestClient) -> None:
    assert client.get("/media/demo/..%2Fsecret.png").status_code == 404
    assert client.get("/media/demo/UPPER.png").status_code == 404


def test_image_links_use_the_address_the_app_called(client: TestClient) -> None:
    # The Android emulator reaches this computer as 10.0.2.2.
    response = client.get("/api/v1/hotels/htl_cliff", headers={"Host": "10.0.2.2:8000"})
    assert response.json()["hotel"]["imageUrl"] == (
        "http://10.0.2.2:8000/media/demo/htl_cliff-1.png"
    )


def test_request_ids_and_limits(client: TestClient) -> None:
    from app.core.config import settings

    response = client.get("/health")
    assert len(response.headers["X-Request-ID"]) == 16
    given = client.get("/health", headers={"X-Request-ID": "trace-123456"})
    assert given.headers["X-Request-ID"] == "trace-123456"
    odd = client.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert odd.headers["X-Request-ID"] != "bad id with spaces"

    big = client.post("/api/v1/auth/login", content=b"x" * (settings.max_body_bytes + 1))
    assert big.status_code == 413
    assert big.json()["error"]["code"] == "request_too_large"

    settings.requests_per_minute = 3
    try:
        codes = [client.get("/api/v1/offers").status_code for _ in range(4)]
        assert codes == [200, 200, 200, 429]
        assert client.get("/health").status_code == 200  # never limited
    finally:
        settings.requests_per_minute = 0
