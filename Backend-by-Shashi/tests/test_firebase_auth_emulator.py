"""The Firebase account adapter against the local Auth emulator: real sign-up, login,
refresh, profile changes, reset emails and deletion, without a Firebase project.

Skipped unless FIREBASE_AUTH_EMULATOR_HOST is set. To run them:

    firebase emulators:start --only firestore,auth --project demo-travel-verse
    FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 uv run pytest tests/test_firebase_auth_emulator.py
"""

import os
import secrets
from collections.abc import AsyncIterator

import firebase_admin
import httpx
import pytest

from app.features.authentication.identity import (
    Account,
    EmailTaken,
    InvalidCredentials,
    InvalidToken,
    PhoneTaken,
)
from app.integrations.firebase.auth import FirebaseIdentity

EMULATOR = os.environ.get("FIREBASE_AUTH_EMULATOR_HOST")
PROJECT = "demo-travel-verse"


@pytest.fixture
async def firebase() -> AsyncIterator[FirebaseIdentity]:
    if not EMULATOR:
        pytest.skip("FIREBASE_AUTH_EMULATOR_HOST isn't set")
    # Password login always uses the emulator's default project, which a local server
    # may share, so this test uses its own emails and numbers and deletes only those.
    try:
        app = firebase_admin.get_app("auth-emulator-tests")
    except ValueError:
        app = firebase_admin.initialize_app(
            options={"projectId": PROJECT}, name="auth-emulator-tests"
        )
    async with httpx.AsyncClient() as http:
        # The emulator accepts any Web API key.
        yield FirebaseIdentity(app=app, web_api_key="any", emulator_host=EMULATOR, http=http)


RUN = secrets.token_hex(4)
# Ten-digit numbers starting 6-9, different on every run.
BASE = 6_000_000_000 + int(RUN, 16) % 1_000_000_000


def email(name: str) -> str:
    return f"{name}.{RUN}@example.com"


def phone(offset: int) -> str:
    return str(BASE + offset)


async def test_account_life(firebase: FirebaseIdentity) -> None:
    asha, ravi = email("asha"), email("ravi")
    p1, p2, p3, p4 = phone(0), phone(1), phone(2), phone(3)
    account = await firebase.create_account(
        full_name="Asha Raman", email=asha, phone=p1, password="travel2026"
    )
    assert account == Account(account.uid, "Asha Raman", asha, p1)

    with pytest.raises(EmailTaken):
        await firebase.create_account(full_name="X", email=asha, phone=p2, password="travel2026")
    with pytest.raises(PhoneTaken):
        await firebase.create_account(
            full_name="X", email=email("x"), phone=p1, password="travel2026"
        )

    # Login, by email and through the phone number's email.
    session = await firebase.sign_in(asha, "travel2026")
    assert session.uid == account.uid and session.expires_in > 0
    assert await firebase.find_email(p1) == asha
    assert await firebase.find_email(p4) is None
    for address, password in [(asha, "wrong-pass1"), (email("nobody"), "x")]:
        with pytest.raises(InvalidCredentials):
            await firebase.sign_in(address, password)

    owner = await firebase.verify(session.access_token)
    assert (owner.uid, owner.email) == (account.uid, asha)
    with pytest.raises(InvalidToken):
        await firebase.verify("not-a-token")

    refreshed = await firebase.refresh(session.refresh_token)
    assert (await firebase.verify(refreshed.access_token)).uid == account.uid
    with pytest.raises(InvalidToken):
        await firebase.refresh("not-a-refresh-token")

    # Profile changes, and the phone number another account uses.
    updated = await firebase.update_account(account.uid, full_name="Asha R", phone=p3)
    assert (updated.full_name, updated.phone) == ("Asha R", p3)
    other = await firebase.create_account(
        full_name="Ravi", email=ravi, phone=p2, password="travel2026"
    )
    with pytest.raises(PhoneTaken):
        await firebase.update_account(account.uid, full_name="Asha", phone=p2)
    assert await firebase.get_account(other.uid) == other

    # Reset emails: sent for an account, silently skipped without one. The emulator
    # keeps every email it "sent", so count only the new ones.
    def sent() -> list[str]:
        codes = httpx.get(f"http://{EMULATOR}/emulator/v1/projects/{PROJECT}/oobCodes").json()
        return [c["email"] for c in codes.get("oobCodes", [])]

    before = len(sent())
    await firebase.send_password_reset(asha)
    await firebase.send_password_reset(email("nobody"))
    assert sent()[before:] == [asha]

    # Deleting the account stops its tokens and its login.
    await firebase.delete_account(account.uid)
    await firebase.delete_account(account.uid)  # twice is fine
    assert await firebase.get_account(account.uid) is None
    with pytest.raises(InvalidToken):
        await firebase.verify(refreshed.access_token)
    with pytest.raises(InvalidToken):
        await firebase.refresh(refreshed.refresh_token)
    with pytest.raises(InvalidCredentials):
        await firebase.sign_in(asha, "travel2026")
    await firebase.delete_account(other.uid)
