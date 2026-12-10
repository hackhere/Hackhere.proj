"""The contract's objects: every example in the contract reads and writes back unchanged,
and request rules match what the app already checks."""

from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.features.ai_assistant.schemas import ChatRequest, ChatResponse
from app.features.authentication.schemas import (
    AuthResponse,
    LoginRequest,
    PasswordResetRequest,
    SignUpRequest,
)
from app.features.notifications.schemas import NotificationsResponse
from app.features.offers.schemas import OffersResponse
from app.features.room_booking.schemas import BookingsResponse
from app.features.user_profile.schemas import UpdateProfileRequest, UserResponse
from app.schemas.common import ErrorResponse, Hotel

USER = {"id": "usr_1", "fullName": "Asha Raman", "email": "asha@example.com", "phone": "9876543210"}

CONTRACT_EXAMPLES: list[tuple[type[BaseModel], dict[str, Any]]] = [
    (
        OffersResponse,
        {
            "offers": [
                {
                    "code": "EARLY20",
                    "benefit": "20% off",
                    "title": "Early bird stays",
                    "terms": "Book at least 30 days before check-in.",
                    "imageUrl": "https://cdn.example.com/offers/early20.jpg",
                }
            ]
        },
    ),
    (
        Hotel,
        {
            "id": "htl_palmera_cliff",
            "name": "Palmera Cliff Resort",
            "area": "Vagator",
            "city": "Goa",
            "rating": 4.8,
            "reviewCount": 2310,
            "pricePerNight": 11500,
            "amenities": ["beachAccess", "pool", "spa", "breakfast"],
            "imageUrl": "https://cdn.example.com/hotels/palmera/cover.jpg",
            "location": {"latitude": 15.6012, "longitude": 73.7354},
        },
    ),
    (
        ChatResponse,
        {
            "reply": {
                "role": "assistant",
                "text": "Sandbar Bay Cottages in Palolem is right on the beach at ₹3,900 a night.",
                "hotels": [
                    {
                        "id": "htl_sandbar_bay",
                        "name": "Sandbar Bay Cottages",
                        "area": "Palolem",
                        "city": "Goa",
                        "rating": 4.3,
                        "pricePerNight": 3900,
                        "imageUrl": "https://cdn.example.com/hotels/sandbar/cover.jpg",
                    }
                ],
            }
        },
    ),
    (
        AuthResponse,
        {"accessToken": "eyJ...", "expiresIn": 3600, "refreshToken": "AMf...", "user": USER},
    ),
    (UserResponse, {"user": USER}),
    (
        BookingsResponse,
        {
            "bookings": [
                {
                    "id": "bkg_7f3a",
                    "reference": "TV-8K2Q4M",
                    "hotel": {
                        "id": "htl_palmera",
                        "name": "Palmera Cliff Resort",
                        "area": "Vagator",
                        "city": "Goa",
                        "imageUrl": "https://cdn.example.com/hotels/palmera/cover.jpg",
                    },
                    "checkIn": "2026-12-20",
                    "checkOut": "2026-12-23",
                    "rooms": 1,
                    "guests": 2,
                    "totalPrice": 34500,
                    "status": "upcoming",
                }
            ]
        },
    ),
    (
        NotificationsResponse,
        {
            "notifications": [
                {
                    "id": "ntf_19",
                    "kind": "booking",
                    "title": "Booking confirmed",
                    "body": "Palmera Cliff Resort, 20–23 Dec. Reference TV-8K2Q4M.",
                    "createdAt": "2026-12-04T09:30:00Z",
                    "read": False,
                }
            ]
        },
    ),
    (
        ErrorResponse,
        {"error": {"code": "email_taken", "message": "Already used.", "field": "email"}},
    ),
]


@pytest.mark.parametrize(("model", "example"), CONTRACT_EXAMPLES)
def test_contract_examples_round_trip(model: type[BaseModel], example: dict[str, Any]) -> None:
    parsed = model.model_validate(example)
    assert parsed.model_dump(mode="json", exclude_none=True) == example


SIGN_UP = {
    "fullName": "Asha Raman",
    "email": "asha@example.com",
    "phone": "9876543210",
    "password": "travel2026",
}


def test_sign_up_is_trimmed_and_email_lowercased() -> None:
    request = SignUpRequest.model_validate(
        SIGN_UP | {"fullName": "  Asha Raman ", "email": " Asha@Example.COM "}
    )
    assert request.full_name == "Asha Raman"
    assert request.email == "asha@example.com"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("fullName", "   "),
        ("email", "asha@example"),
        ("email", "asha.example.com"),
        ("phone", "5876543210"),  # must start with 6-9
        ("phone", "987654321"),  # nine digits
        ("phone", "+919876543210"),
        ("password", "short1"),
        ("password", "longpassword"),  # no number
        ("password", "12345678"),  # no letter
    ],
)
def test_sign_up_rules(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        SignUpRequest.model_validate(SIGN_UP | {field: value})


@pytest.mark.parametrize("model", [LoginRequest, PasswordResetRequest])
def test_exactly_one_of_email_and_phone(model: type[BaseModel]) -> None:
    password = {"password": "x"} if model is LoginRequest else {}
    model.model_validate({"email": "asha@example.com", **password})
    model.model_validate({"phone": "9876543210", **password})
    with pytest.raises(ValidationError):
        model.model_validate(password)
    with pytest.raises(ValidationError):
        model.model_validate({"email": "asha@example.com", "phone": "9876543210", **password})


def test_profile_update_uses_sign_up_rules() -> None:
    UpdateProfileRequest.model_validate({"fullName": "Asha", "phone": "9876543210"})
    with pytest.raises(ValidationError):
        UpdateProfileRequest.model_validate({"fullName": "Asha", "phone": "123"})


def message(role: str, text: str = "Hi", **extra: Any) -> dict[str, Any]:
    return {"role": role, "text": text, **extra}


def test_chat_request_from_the_contract() -> None:
    ChatRequest.model_validate(
        {
            "messages": [
                message("user", "Find hotels near the beach"),
                message("assistant", "Here are two.", hotelIds=["htl_a", "htl_b"]),
                message("user", "Anything under ₹5,000?"),
            ]
        }
    )


@pytest.mark.parametrize(
    "messages",
    [
        [],
        [message("assistant")],  # must end with the user
        [message("user", "x" * 2001)],
        [message("user", "")],
        [message("user", hotelIds=["htl_a"])],
        [message("user")] * 51,
    ],
)
def test_chat_request_rules(messages: list[dict[str, Any]]) -> None:
    with pytest.raises(ValidationError):
        ChatRequest.model_validate({"messages": messages})


def test_notification_times_need_a_time_zone() -> None:
    with pytest.raises(ValidationError):
        NotificationsResponse.model_validate(
            {
                "notifications": [
                    {
                        "id": "n",
                        "kind": "general",
                        "title": "t",
                        "body": "b",
                        "createdAt": "2026-12-04T09:30:00",
                        "read": True,
                    }
                ]
            }
        )
