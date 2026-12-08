"""Where accounts and passwords live, behind one interface.

Firebase holds them in production (`app/integrations/firebase/auth.py`). `memory.py`
keeps them in this process for tests and for trying the app before a Firebase project
exists. The backend itself never stores or logs a password.
"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class Account:
    uid: str
    full_name: str
    email: str
    # Ten digits, without +91.
    phone: str


@dataclass(frozen=True)
class Session:
    """What a successful login or refresh gives: a short-lived token for 🔒 calls and a
    long-lived one to get the next."""

    uid: str
    access_token: str
    expires_in: int
    refresh_token: str


@dataclass(frozen=True)
class TokenOwner:
    uid: str
    email: str | None
    roles: list[str] = field(default_factory=list)


class IdentityError(Exception):
    pass


class InvalidCredentials(IdentityError):
    """Wrong password, or no such account; the caller can't tell which."""


class InvalidToken(IdentityError):
    """A login or refresh token that is malformed, expired or revoked."""


class EmailTaken(IdentityError):
    pass


class PhoneTaken(IdentityError):
    pass


class TooManyAttempts(IdentityError):
    def __init__(self, retry_after: int) -> None:
        super().__init__(f"Too many attempts; retry after {retry_after} seconds.")
        self.retry_after = retry_after


class IdentityUnavailable(IdentityError):
    """The account service couldn't be reached or answered unexpectedly."""


class IdentityProvider(Protocol):
    async def create_account(
        self, *, full_name: str, email: str, phone: str, password: str
    ) -> Account:
        """Raises EmailTaken or PhoneTaken."""
        ...

    async def sign_in(self, email: str, password: str) -> Session:
        """Raises InvalidCredentials or TooManyAttempts."""
        ...

    async def refresh(self, refresh_token: str) -> Session:
        """Raises InvalidToken."""
        ...

    async def verify(self, access_token: str) -> TokenOwner:
        """Raises InvalidToken, including for revoked tokens and deleted accounts."""
        ...

    async def find_email(self, phone: str) -> str | None: ...

    async def get_account(self, uid: str) -> Account | None: ...

    async def find_account(self, email: str) -> Account | None:
        """The account with this email, for staff tools; never exposed to the app."""
        ...

    async def update_account(self, uid: str, *, full_name: str, phone: str) -> Account:
        """Raises PhoneTaken."""
        ...

    async def delete_account(self, uid: str) -> None:
        """Also makes every token of the account stop working."""
        ...

    async def send_password_reset(self, email: str) -> None:
        """Emails a reset link. Says nothing about whether the account exists."""
        ...
