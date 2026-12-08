"""Accounts kept in this process's memory: for tests, and for trying the app before a
Firebase project is connected. Everything is lost on restart, nothing is emailed, and
the server refuses this in production.

Passwords are kept only as salted scrypt hashes, even here.
"""

import hashlib
import hmac
import logging
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from app.features.authentication.identity import (
    Account,
    EmailTaken,
    InvalidCredentials,
    InvalidToken,
    PhoneTaken,
    Session,
    TokenOwner,
)

logger = logging.getLogger(__name__)

TOKEN_SECONDS = 3600


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


@dataclass(frozen=True)
class _Record:
    account: Account
    salt: bytes
    password_hash: bytes
    roles: tuple[str, ...] = ()


class MemoryIdentity:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._records: dict[str, _Record] = {}
        # token -> (uid, expires at)
        self._access: dict[str, tuple[str, float]] = {}
        # refresh token -> uid
        self._refresh: dict[str, str] = {}
        # Emails a reset link was asked for; tests read it.
        self.password_resets: list[str] = []

    def _find(self, *, email: str | None = None, phone: str | None = None) -> _Record | None:
        for record in self._records.values():
            if email is not None and record.account.email == email:
                return record
            if phone is not None and record.account.phone == phone:
                return record
        return None

    def _session(self, uid: str) -> Session:
        access = secrets.token_urlsafe(32)
        refresh = secrets.token_urlsafe(32)
        self._access[access] = (uid, self._clock() + TOKEN_SECONDS)
        self._refresh[refresh] = uid
        return Session(uid, access, TOKEN_SECONDS, refresh)

    async def create_account(
        self, *, full_name: str, email: str, phone: str, password: str
    ) -> Account:
        if self._find(email=email):
            raise EmailTaken
        if self._find(phone=phone):
            raise PhoneTaken
        uid = f"usr_{secrets.token_hex(6)}"
        salt = secrets.token_bytes(16)
        account = Account(uid, full_name, email, phone)
        self._records[uid] = _Record(account, salt, _hash(password, salt))
        return account

    async def sign_in(self, email: str, password: str) -> Session:
        record = self._find(email=email)
        if record is None:
            # Spend the same time as a real check, so timing doesn't reveal the account.
            _hash(password, b"\0" * 16)
            raise InvalidCredentials
        if not hmac.compare_digest(_hash(password, record.salt), record.password_hash):
            raise InvalidCredentials
        return self._session(record.account.uid)

    async def refresh(self, refresh_token: str) -> Session:
        uid = self._refresh.pop(refresh_token, None)
        if uid is None or uid not in self._records:
            raise InvalidToken
        return self._session(uid)

    async def verify(self, access_token: str) -> TokenOwner:
        uid, expires_at = self._access.get(access_token, ("", 0.0))
        record = self._records.get(uid)
        if record is None or expires_at <= self._clock():
            raise InvalidToken
        return TokenOwner(uid, record.account.email, list(record.roles))

    async def find_email(self, phone: str) -> str | None:
        record = self._find(phone=phone)
        return record.account.email if record else None

    async def get_account(self, uid: str) -> Account | None:
        record = self._records.get(uid)
        return record.account if record else None

    async def find_account(self, email: str) -> Account | None:
        record = self._find(email=email.strip().lower())
        return record.account if record else None

    async def update_account(self, uid: str, *, full_name: str, phone: str) -> Account:
        record = self._records[uid]
        other = self._find(phone=phone)
        if other is not None and other.account.uid != uid:
            raise PhoneTaken
        account = replace(record.account, full_name=full_name, phone=phone)
        self._records[uid] = replace(record, account=account)
        return account

    async def delete_account(self, uid: str) -> None:
        self._records.pop(uid, None)
        self._access = {t: v for t, v in self._access.items() if v[0] != uid}
        self._refresh = {t: u for t, u in self._refresh.items() if u != uid}

    async def send_password_reset(self, email: str) -> None:
        if self._find(email=email):
            self.password_resets.append(email)
            logger.info("password_reset_not_sent: the memory account store sends no email")
