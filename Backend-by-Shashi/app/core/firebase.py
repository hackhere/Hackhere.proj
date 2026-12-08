import os
from functools import lru_cache

import firebase_admin
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import AsyncClient
from google.cloud.firestore import Client as FirestoreClient
from google.oauth2 import service_account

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
            credential = AnonymousCredentials()  # type: ignore[no-untyped-call]
        elif settings.firebase_credentials_file:
            credential = credentials.Certificate(settings.firebase_credentials_file)
        else:
            credential = credentials.ApplicationDefault()

        return firebase_admin.initialize_app(credential=credential, options=options)


def get_firestore_client() -> FirestoreClient:
    client: FirestoreClient = firestore.client(app=get_firebase_app())
    return client


@lru_cache
def get_async_firestore() -> AsyncClient:
    """The Firestore client the API uses (async, so requests don't block each other).

    With FIRESTORE_EMULATOR_HOST it talks to the local emulator and needs no
    credentials. Otherwise it uses FIREBASE_CREDENTIALS_FILE, or Google's default
    credentials when that isn't set.
    """
    if settings.firestore_emulator_host:
        os.environ.setdefault("FIRESTORE_EMULATOR_HOST", settings.firestore_emulator_host)
        return AsyncClient(project=settings.firebase_project_id or "demo-travel-verse")
    if settings.firebase_credentials_file:
        creds = service_account.Credentials.from_service_account_file(  # type: ignore[no-untyped-call]
            settings.firebase_credentials_file
        )
        return AsyncClient(
            project=settings.firebase_project_id or creds.project_id, credentials=creds
        )
    return AsyncClient(project=settings.firebase_project_id)
