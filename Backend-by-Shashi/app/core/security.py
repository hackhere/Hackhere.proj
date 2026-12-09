"""Who is calling: the login token check behind every 🔒 endpoint."""

import logging
from functools import lru_cache
from typing import Annotated, TypedDict

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.errors import ApiError
from app.features.authentication.identity import (
    IdentityProvider,
    IdentityUnavailable,
    InvalidToken,
)

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(TypedDict):
    uid: str
    email: str | None
    roles: list[str]


@lru_cache
def get_identity() -> IdentityProvider:
    """The account store AUTH_PROVIDER names. Tests replace it."""
    if settings.auth_provider == "firebase":
        from app.core.firebase import get_firebase_app
        from app.integrations.firebase.auth import FirebaseIdentity

        assert settings.firebase_web_api_key is not None  # checked by Settings
        return FirebaseIdentity(
            app=get_firebase_app(),
            web_api_key=settings.firebase_web_api_key.get_secret_value(),
            emulator_host=settings.firebase_auth_emulator_host,
        )
    from app.features.authentication.memory import MemoryIdentity

    logger.warning("accounts_in_memory: accounts are lost on restart; set AUTH_PROVIDER")
    return MemoryIdentity()


def _unauthorized(message: str) -> HTTPException:
    # The error handler sends this as `401 unauthorized` (API contract section 8).
    return HTTPException(status_code=401, detail=message, headers={"WWW-Authenticate": "Bearer"})


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    identity: Annotated[IdentityProvider, Depends(get_identity)],
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Log in to continue.")
    try:
        owner = await identity.verify(credentials.credentials)
    except InvalidToken as exc:
        # Firebase's reason (expired, revoked, clock ahead…) without the token itself.
        logger.info("login_token_rejected", extra={"reason": str(exc.__cause__ or exc)[:200]})
        raise _unauthorized("The login token is invalid or has expired.") from exc
    except IdentityUnavailable as exc:
        raise ApiError(503, "service_unavailable", "Accounts are unavailable right now.") from exc
    return {"uid": owner.uid, "email": owner.email, "roles": owner.roles}


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]


async def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    identity: Annotated[IdentityProvider, Depends(get_identity)],
) -> AuthenticatedUser | None:
    """For endpoints open to everyone that do more when signed in. No token means a
    guest; a bad token is still refused, so the app knows to log in again."""
    if credentials is None:
        return None
    return await get_current_user(credentials, identity)


OptionalUser = Annotated[AuthenticatedUser | None, Depends(get_optional_user)]
