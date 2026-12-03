import os

import firebase_admin
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client as FirestoreClient

from app.core.config import settings


def get_firebase_app() -> firebase_admin.App:
    try:
        return firebase_admin.get_app()
    except ValueError:
        options: dict[str, str] = {}
        if settings.firebase_project_id:
            options["projectId"] = settings.firebase_project_id

        if settings.firebase_auth_emulator_host:
            # Emulator tokens are unsigned. This branch must never be used in deployed services.
            os.environ.setdefault(
                "FIREBASE_AUTH_EMULATOR_HOST", settings.firebase_auth_emulator_host
            )
            if settings.firestore_emulator_host:
                os.environ.setdefault("FIRESTORE_EMULATOR_HOST", settings.firestore_emulator_host)
            credential = AnonymousCredentials()
        else:
            credential = credentials.ApplicationDefault()

        return firebase_admin.initialize_app(credential=credential, options=options)


def get_firestore_client() -> FirestoreClient:
    return firestore.client(app=get_firebase_app())
