"""Log in, create account, password reset and refresh (contract section 5, v0.4 section 4).

The account store (Firebase, or memory while developing) checks passwords; this module
applies the contract's rules and answers, and limits how often each is tried.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from app.core.errors import ApiError
from app.core.rate_limit import Limit, RateLimiter
from app.features.authentication.identity import (
    Account,
    EmailTaken,
    IdentityProvider,
    IdentityUnavailable,
    InvalidCredentials,
    InvalidToken,
    PhoneTaken,
    Session,
    TooManyAttempts,
)
from app.features.authentication.schemas import (
    AuthResponse,
    LoginRequest,
    PasswordResetRequest,
    RefreshRequest,
    SignUpRequest,
    TokenResponse,
)
from app.features.user_profile.schemas import User

_SLOW_DOWN = "Too many attempts. Please wait and try again."
MINUTE = 60
HOUR = 60 * MINUTE
DAY = 24 * HOUR


@dataclass(frozen=True)
class AuthLimits:
    """How often each step may be tried, per IP address and per account."""

    login_ip: RateLimiter
    login_account: RateLimiter
    signup_ip: RateLimiter
    reset_ip: RateLimiter
    reset_account: RateLimiter
    refresh_ip: RateLimiter

    @classmethod
    def default(cls) -> "AuthLimits":
        def limiter(*limits: Limit) -> RateLimiter:
            return RateLimiter(limits, _SLOW_DOWN)

        return cls(
            login_ip=limiter(Limit(20, MINUTE), Limit(200, DAY)),
            login_account=limiter(Limit(10, 15 * MINUTE)),
            signup_ip=limiter(Limit(5, 10 * MINUTE), Limit(30, DAY)),
            reset_ip=limiter(Limit(5, 10 * MINUTE), Limit(50, DAY)),
            reset_account=limiter(Limit(3, HOUR)),
            refresh_ip=limiter(Limit(60, MINUTE)),
        )


@contextmanager
def account_errors() -> Iterator[None]:
    """The account store's failures as the contract's answers."""
    try:
        yield
    except InvalidCredentials as exc:
        raise ApiError(
            401, "invalid_credentials", "The email, phone number or password is wrong."
        ) from exc
    except EmailTaken as exc:
        raise ApiError(
            409, "email_taken", "An account already uses this email.", field="email"
        ) from exc
    except PhoneTaken as exc:
        raise ApiError(
            409, "phone_taken", "An account already uses this phone number.", field="phone"
        ) from exc
    except TooManyAttempts as exc:
        raise ApiError(429, "too_many_attempts", _SLOW_DOWN, retry_after=exc.retry_after) from exc
    except IdentityUnavailable as exc:
        raise ApiError(503, "service_unavailable", "Accounts are unavailable right now.") from exc


def to_user(account: Account) -> User:
    return User(
        id=account.uid, full_name=account.full_name, email=account.email, phone=account.phone
    )


def _account_key(request: LoginRequest | PasswordResetRequest) -> str:
    return f"email:{request.email}" if request.email else f"phone:{request.phone}"


class AuthService:
    def __init__(self, identity: IdentityProvider, limits: AuthLimits, caller: str) -> None:
        self.identity = identity
        self.limits = limits
        self.caller = caller

    async def _logged_in(self, session: Session) -> AuthResponse:
        account = await self.identity.get_account(session.uid)
        if account is None:  # deleted between the two calls
            raise InvalidCredentials
        return AuthResponse(
            access_token=session.access_token,
            expires_in=session.expires_in,
            refresh_token=session.refresh_token,
            user=to_user(account),
        )

    async def sign_up(self, request: SignUpRequest) -> AuthResponse:
        self.limits.signup_ip.hit(self.caller)
        with account_errors():
            await self.identity.create_account(
                full_name=request.full_name,
                email=request.email,
                phone=request.phone,
                password=request.password,
            )
            session = await self.identity.sign_in(request.email, request.password)
            return await self._logged_in(session)

    async def log_in(self, request: LoginRequest) -> AuthResponse:
        self.limits.login_ip.hit(self.caller)
        self.limits.login_account.hit(_account_key(request))
        with account_errors():
            email = request.email
            if email is None:
                assert request.phone is not None  # exactly one is set
                email = await self.identity.find_email(request.phone)
                if email is None:
                    raise InvalidCredentials
            session = await self.identity.sign_in(email, request.password)
            return await self._logged_in(session)

    async def reset_password(self, request: PasswordResetRequest) -> None:
        """Always succeeds for the caller, account or not (contract section 5.3)."""
        self.limits.reset_ip.hit(self.caller)
        self.limits.reset_account.hit(_account_key(request))
        with account_errors():
            email = request.email
            if email is None:
                assert request.phone is not None
                # The link goes to the account's email (v0.4 section 3.2).
                email = await self.identity.find_email(request.phone)
            if email is not None:
                await self.identity.send_password_reset(email)

    async def refresh(self, request: RefreshRequest) -> TokenResponse:
        self.limits.refresh_ip.hit(self.caller)
        try:
            with account_errors():
                session = await self.identity.refresh(request.refresh_token)
        except InvalidToken as exc:
            raise ApiError(401, "unauthorized", "Log in again.") from exc
        return TokenResponse(
            access_token=session.access_token,
            expires_in=session.expires_in,
            refresh_token=session.refresh_token,
        )
