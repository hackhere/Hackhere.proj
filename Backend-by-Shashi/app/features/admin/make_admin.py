"""Make an existing account an admin: the way to create the first one.

    uv run python -m app.features.admin.make_admin someone@example.com

The account must already exist (sign up in the app first). It uses the Firestore and
Firebase Authentication that the settings point at, and writes an audit entry with
the actor `cli`. Later admins can be made from the portal (`PUT /admin/users/{uid}/access`).
"""

import asyncio
import sys
from dataclasses import replace

from app.core.clock import utc_now
from app.core.config import settings
from app.core.documents import Documents, Tx
from app.core.roles import Role
from app.core.security import get_identity
from app.features.staff.repository import Audit, put_staff, staff_in_tx


async def make_admin(docs: Documents, uid: str) -> bool:
    """Gives `uid` the admin role. Returns False if they already had it."""

    async def attempt(tx: Tx) -> bool:
        current = await staff_in_tx(tx, uid)
        if current.has(Role.ADMIN):
            return False
        updated = put_staff(tx, replace(current, roles=(*current.roles, Role.ADMIN)))
        Audit(
            actor_uid="cli",
            action="staff.access",
            target=f"staff/{uid}",
            at=utc_now(),
            before={"roles": list(current.roles)},
            after={"roles": list(updated.roles)},
        ).write(tx)
        return True

    return await docs.run(attempt)


async def run(email: str) -> int:
    from app.core.firebase import get_async_firestore
    from app.integrations.firebase.documents import FirestoreDocuments

    account = await get_identity().find_account(email)
    if account is None:
        print(f"No account has the email {email}. Sign up in the app first.")
        return 1
    changed = await make_admin(FirestoreDocuments(get_async_firestore()), account.uid)
    print(f"{email} is {'now' if changed else 'already'} an admin.")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    if settings.data_store != "firestore" or settings.auth_provider != "firebase":
        print(
            "Needs DATA_STORE=firestore and AUTH_PROVIDER=firebase (memory data is lost on exit)."
        )
        return 1
    return asyncio.run(run(argv[0]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
