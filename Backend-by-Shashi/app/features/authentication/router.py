"""/auth endpoints (API contract section 5; refresh from the v0.4 proposal, section 4)."""

from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.rate_limit import client_key
from app.core.security import get_identity
from app.deps import Notifications
from app.features.authentication.identity import IdentityProvider
from app.features.authentication.schemas import (
    AuthResponse,
    LoginRequest,
    PasswordResetRequest,
    RefreshRequest,
    SignUpRequest,
    TokenResponse,
)
from app.features.authentication.service import AuthLimits, AuthService
from app.features.notifications.schemas import NotificationKind

router = APIRouter(prefix="/auth")


@lru_cache
def get_auth_limits() -> AuthLimits:
    return AuthLimits.default()


def get_auth_service(
    request: Request,
    identity: Annotated[IdentityProvider, Depends(get_identity)],
    limits: Annotated[AuthLimits, Depends(get_auth_limits)],
) -> AuthService:
    return AuthService(identity, limits, client_key(request))


Auth = Annotated[AuthService, Depends(get_auth_service)]


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def sign_up(body: SignUpRequest, auth: Auth, notifications: Notifications) -> AuthResponse:
    """Create an account and log in to it."""
    response = await auth.sign_up(body)
    await notifications.add(
        response.user.id,
        NotificationKind.ACCOUNT,
        "Welcome to Travel Verse",
        "Your account is ready. Tap the heart on any hotel to save it to your wishlist.",
    )
    return response


@router.post("/login", response_model=AuthResponse)
async def log_in(body: LoginRequest, auth: Auth) -> AuthResponse:
    """Log in with an email or a phone number, and the password."""
    return await auth.log_in(body)


@router.post("/password-reset", status_code=status.HTTP_202_ACCEPTED)
async def reset_password(body: PasswordResetRequest, auth: Auth) -> Response:
    """Email a link to choose a new password. Answers 202 whether or not the account
    exists."""
    await auth.reset_password(body)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, auth: Auth) -> TokenResponse:
    """Swap a refresh token for a new login token. Save the new refresh token too."""
    return await auth.refresh(body)
