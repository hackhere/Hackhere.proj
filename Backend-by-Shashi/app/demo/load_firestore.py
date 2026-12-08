"""Load the demo hotels into Firestore.

    uv run python -m app.demo.load_firestore

Writes the demo data from `app/demo/` (see `seed.py`) to the Firestore that the
settings point at (the emulator when FIRESTORE_EMULATOR_HOST is set). Running it again
gives the same result. It refuses to run when APP_ENV is production or DEMO_DATA is off.
"""

import asyncio
import sys

from app.core.config import settings
from app.core.firebase import get_async_firestore
from app.demo.seed import seed_demo
from app.integrations.firebase.documents import FirestoreDocuments


async def load() -> int:
    return await seed_demo(FirestoreDocuments(get_async_firestore()))


def main() -> int:
    if settings.app_env == "production" or not settings.demo_data:
        print("Refusing: demo hotels can't be loaded with APP_ENV=production or DEMO_DATA off.")
        return 1
    target = settings.firestore_emulator_host or f"project {settings.firebase_project_id}"
    written = asyncio.run(load())
    print(f"Wrote {written} documents to Firestore ({target}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
