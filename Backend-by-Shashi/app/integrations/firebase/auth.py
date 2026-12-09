"""Accounts in Firebase Authentication. The only module that talks to Firebase Auth.

- The Admin SDK (with the service account) creates, finds, updates and deletes accounts
  and checks login tokens, including whether they were revoked.
- Firebase's REST API (with the project's Web API key) checks passwords, swaps refresh
  tokens and sends reset emails, which the Admin SDK can't do.

Phone numbers are stored in Firebase as +91 followed by the ten digits.
"""

import logging
from collections.abc import Callable
from typing import Any, NoReturn, TypeVar

import firebase_admin
import httpx
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
from starlette.concurrency import run_in_threadpool

from app.features.authentication.identity import (
    Account,
    EmailTaken,
    IdentityUnavailable,
    InvalidCredentials,
    InvalidToken,
    PhoneTaken,
    Session,
    TokenOwner,
    TooManyAttempts,
)

logger = logging.getLogger(__name__)

COUNTRY_CODE = "+91"
REQUEST_TIMEOUT_SECONDS = 10.0
TOKEN_CLOCK_SKEW_SECONDS = 10
# Firebase doesn't say how long to wait after TOO_MANY_ATTEMPTS_TRY_LATER.
RETRY_AFTER_SECONDS = 60

_WRONG_LOGIN = {
    "INVALID_LOGIN_CREDENTIALS",
    "EMAIL_NOT_FOUND",
    "INVALID_PASSWORD",
    "USER_DISABLED",
    "INVALID_EMAIL",
}
_BAD_REFRESH = {
    "TOKEN_EXPIRED",
    "USER_DISABLED",
    "USER_NOT_FOUND",
    "INVALID_REFRESH_TOKEN",
    "INVALID_GRANT_TYPE",
    "MISSING_REFRESH_TOKEN",
}

T = TypeVar("T")


def _account(user: auth.UserRecord) -> Account:
    phone = user.phone_number or ""
    return Account(
        uid=user.uid,
        full_name=user.display_name or "",
        email=user.email or "",
        phone=phone.removeprefix(COUNTRY_CODE),
    )


class _RestError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        # Firebase's reason, such as "INVALID_LOGIN_CREDENTIALS" or
        # "TOO_MANY_ATTEMPTS_TRY_LATER : ...".
        self.reason = reason.split(" ", 1)[0]


class FirebaseIdentity:
    def __init__(
        self,
        *,
        app: firebase_admin.App,
        web_api_key: str,
        emulator_host: str | None = None,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self._app = app
        self._key = web_api_key
        if emulator_host:
            self._identity_url = f"http://{emulator_host}/identitytoolkit.googleapis.com/v1"
            self._token_url = f"http://{emulator_host}/securetoken.googleapis.com/v1/token"
        else:
            self._identity_url = "https://identitytoolkit.googleapis.com/v1"
            self._token_url = "https://securetoken.googleapis.com/v1/token"
        self._http = http or httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS)

    # Calls

    async def _admin(self, call: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """An Admin SDK call, off the event loop. Errors the caller doesn't handle mean
        Firebase isn't working."""
        try:
            return await run_in_threadpool(call, *args, app=self._app, **kwargs)
        except (
            auth.EmailAlreadyExistsError,
            auth.PhoneNumberAlreadyExistsError,
            auth.UserNotFoundError,
            auth.InvalidIdTokenError,
            auth.UserDisabledError,
        ):
            raise
        except (FirebaseError, ValueError) as exc:
            logger.error("firebase_admin_failed", exc_info=exc)
            raise IdentityUnavailable from exc

    async def _rest(self, url: str, **request: Any) -> dict[str, Any]:
        try:
            response = await self._http.post(url, params={"key": self._key}, **request)
        except httpx.HTTPError as exc:
            logger.error("firebase_rest_unreachable", exc_info=exc)
            raise IdentityUnavailable from exc
        if response.status_code >= 400:
            try:
                reason = str(response.json()["error"]["message"])
            except (ValueError, KeyError, TypeError):
                reason = f"HTTP {response.status_code}"
            raise _RestError(reason)
        body: dict[str, Any] = response.json()
        return body

    def _rejected(
        self, error: _RestError, expected: set[str], raise_as: type[Exception]
    ) -> NoReturn:
        if error.reason == "TOO_MANY_ATTEMPTS_TRY_LATER":
            raise TooManyAttempts(RETRY_AFTER_SECONDS) from error
        if error.reason in expected:
            raise raise_as from error
        # A bad API key, a disabled sign-in method or an outage.
        logger.error("firebase_rest_failed: %s", error.reason)
        raise IdentityUnavailable from error

    # Accounts

    async def create_account(
        self, *, full_name: str, email: str, phone: str, password: str
    ) -> Account:
        try:
            user = await self._admin(
                auth.create_user,
                display_name=full_name,
                email=email,
                phone_number=COUNTRY_CODE + phone,
                password=password,
            )
        except auth.EmailAlreadyExistsError as exc:
            raise EmailTaken from exc
        except auth.PhoneNumberAlreadyExistsError as exc:
            raise PhoneTaken from exc
        return _account(user)

    async def find_email(self, phone: str) -> str | None:
        try:
            user = await self._admin(auth.get_user_by_phone_number, COUNTRY_CODE + phone)
        except auth.UserNotFoundError:
            return None
        return user.email or None

    async def get_account(self, uid: str) -> Account | None:
        try:
            return _account(await self._admin(auth.get_user, uid))
        except auth.UserNotFoundError:
            return None

    async def find_account(self, email: str) -> Account | None:
        try:
            return _account(await self._admin(auth.get_user_by_email, email.strip().lower()))
        except auth.UserNotFoundError:
            return None

    async def update_account(self, uid: str, *, full_name: str, phone: str) -> Account:
        try:
            user = await self._admin(
                auth.update_user, uid, display_name=full_name, phone_number=COUNTRY_CODE + phone
            )
        except auth.PhoneNumberAlreadyExistsError as exc:
            raise PhoneTaken from exc
        return _account(user)

    async def delete_account(self, uid: str) -> None:
        try:
            await self._admin(auth.delete_user, uid)
        except auth.UserNotFoundError:
            pass  # Already gone.

    # Logging in

    async def sign_in(self, email: str, password: str) -> Session:
        try:
            body = await self._rest(
                f"{self._identity_url}/accounts:signInWithPassword",
                json={"email": email, "password": password, "returnSecureToken": True},
            )
        except _RestError as error:
            self._rejected(error, _WRONG_LOGIN, InvalidCredentials)
        return Session(
            uid=body["localId"],
            access_token=body["idToken"],
            expires_in=int(body["expiresIn"]),
            refresh_token=body["refreshToken"],
        )

    async def refresh(self, refresh_token: str) -> Session:
        try:
            body = await self._rest(
                self._token_url,
                data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            )
        except _RestError as error:
            self._rejected(error, _BAD_REFRESH, InvalidToken)
        return Session(
            uid=body["user_id"],
            access_token=body["id_token"],
            expires_in=int(body["expires_in"]),
            refresh_token=body["refresh_token"],
        )

    async def verify(self, access_token: str) -> TokenOwner:
        try:
            # check_revoked: a deleted, disabled or signed-out account's tokens fail.
            # clock_skew_seconds: a computer whose clock runs a few seconds behind
            # Google's would otherwise refuse a token that was just issued.
            claims = await self._admin(
                auth.verify_id_token,
                access_token,
                check_revoked=True,
                clock_skew_seconds=TOKEN_CLOCK_SKEW_SECONDS,
            )
        except (auth.InvalidIdTokenError, auth.UserDisabledError, auth.UserNotFoundError) as exc:
            raise InvalidToken from exc
        roles = claims.get("roles", [])
        return TokenOwner(
            uid=str(claims["uid"]),
            email=claims.get("email"),
            roles=[str(r) for r in roles] if isinstance(roles, list) else [],
        )

    async def send_password_reset(self, email: str) -> None:
        try:
            await self._rest(
                f"{self._identity_url}/accounts:sendOobCode",
                json={"requestType": "PASSWORD_RESET", "email": email},
            )
        except _RestError as error:
            if error.reason in {"EMAIL_NOT_FOUND", "INVALID_EMAIL"}:
                return  # No such account: say nothing, so the answer doesn't reveal it.
            self._rejected(error, set(), IdentityUnavailable)
