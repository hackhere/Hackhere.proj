"""Log in, create account, password reset and refresh (API contract section 5, v0.4 section 4)."""

from typing import Self

from pydantic import Field, model_validator

from app.features.user_profile.schemas import User
from app.schemas.common import ApiModel
from app.schemas.validation import Email, FullName, NewPassword, Phone


class _EmailOrPhone(ApiModel):
    email: Email | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        if (self.email is None) == (self.phone is None):
            raise ValueError("Send exactly one of email and phone.")
        return self


class LoginRequest(_EmailOrPhone):
    # No strength rules here: they apply when a password is chosen, not when it's typed.
    password: str = Field(min_length=1, max_length=128)


class PasswordResetRequest(_EmailOrPhone):
    pass


class SignUpRequest(ApiModel):
    full_name: FullName
    email: Email
    phone: Phone
    password: NewPassword


class RefreshRequest(ApiModel):
    refresh_token: str = Field(min_length=1)


class TokenResponse(ApiModel):
    access_token: str
    expires_in: int
    refresh_token: str


class AuthResponse(TokenResponse):
    """Login (200) and sign-up (201)."""

    user: User
