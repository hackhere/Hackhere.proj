import logging
from typing import Annotated, TypedDict

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth
from starlette.concurrency import run_in_threadpool

from app.core.firebase import get_firebase_app

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(TypedDict):
    uid: str
    email: str | None
    roles: list[str]


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail={
                "code": "AUTH_REQUIRED",
                "message": "A Firebase ID token is required.",
                "details": {},
            },
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = await run_in_threadpool(
            auth.verify_id_token,
            credentials.credentials,
            app=get_firebase_app(),
        )
    except Exception as exc:
        logger.info("firebase_id_token_rejected", extra={"error_type": type(exc).__name__})
        raise HTTPException(
            status_code=401,
            detail={
                "code": "INVALID_TOKEN",
                "message": "The Firebase ID token is invalid.",
                "details": {},
            },
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    roles = claims.get("roles", [])
    if not isinstance(roles, list):
        roles = []
    return {
        "uid": str(claims["uid"]),
        "email": claims.get("email"),
        "roles": [str(role) for role in roles],
    }
