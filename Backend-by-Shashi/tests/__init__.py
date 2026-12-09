"""Tests run on stand-ins, whatever a developer's .env says: it may point at the real
Firebase project. Environment variables outrank .env, and this runs before the app's
settings are read. (Firestore tests use the emulator; see conftest.py.)"""

import os

os.environ.update(
    {
        "APP_ENV": "local",
        "AUTH_PROVIDER": "memory",
        "DATA_STORE": "memory",
        "FILE_STORAGE": "local",
        "PAYMENT_PROVIDER": "mock",
        "AI_PROVIDER": "offline",
        "DEMO_DATA": "true",
    }
)
