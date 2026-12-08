import asyncio
import logging
import secrets
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from functools import lru_cache
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Request

from app.core.clock import today_in_india, utc_now
from app.core.config import settings
from app.core.documents import Documents, MemoryDocuments
from app.core.errors import ApiError
from app.core.firebase import get_async_firestore
from app.core.rate_limit import Limit, RateLimiter
from app.core.roles import Role
from app.core.security import AuthenticatedUser, get_current_user
from app.features.hotel_details.catalogue_store import catalogue_cache
from app.features.hotel_details.repository import CatalogueRepository
from app.features.hotel_details.service import CatalogueService
from app.features.notifications.repository import MemoryNotifications, NotificationStore
from app.features.user_profile.repository import MemoryWishlist, WishlistStore
from app.integrations.ai import claude, gemini
from app.integrations.ai.provider import ChatModel
from app.integrations.firebase.firestore import FirestoreNotifications, FirestoreWishlist
from app.integrations.payments.gateway import PaymentGateway
from app.integrations.storage.files import FileStorage

if TYPE_CHECKING:
    from app.features.payments.service import PaymentService
    from app.features.room_booking.service import BookingService

logger = logging.getLogger(__name__)


def get_today() -> date:
    """Today's date in India. Tests replace it to fix the date."""
    return today_in_india()


def get_now() -> datetime:
    """The current time (UTC, to the second). Tests replace it."""
    return utc_now()


@lru_cache
def _store() -> Documents:
    if settings.data_store == "firestore":
        from app.integrations.firebase.documents import FirestoreDocuments

        return FirestoreDocuments(get_async_firestore())
    return MemoryDocuments()


_seeded: set[int] = set()
_seed_lock = asyncio.Lock()


async def get_documents() -> Documents:
    """Where the API keeps its data: Firestore, or this process's memory with
    DATA_STORE=memory (filled with the demo data on first use). Tests replace it."""
    docs = _store()
    if settings.data_store == "memory" and settings.demo_data and id(docs) not in _seeded:
        async with _seed_lock:
            if id(docs) not in _seeded:
                from app.demo.seed import seed_demo

                await seed_demo(docs)
                _seeded.add(id(docs))
    return docs


Store = Annotated[Documents, Depends(get_documents)]


async def get_catalogue(
    docs: Store, today: Annotated[date, Depends(get_today)]
) -> CatalogueRepository:
    """The listed hotels, from a copy refreshed every minute and after changes."""
    try:
        return await catalogue_cache(docs).get(today)
    except Exception as exc:
        logger.exception("catalogue_unavailable")
        raise ApiError(503, "service_unavailable", "Hotels are unavailable right now.") from exc


def get_catalogue_service(
    repository: Annotated[CatalogueRepository, Depends(get_catalogue)],
    request: Request,
) -> CatalogueService:
    # Without PUBLIC_BASE_URL, links use the address this request came to, such as
    # 10.0.2.2:8000 from the Android emulator or 127.0.0.1:8000 from the browser.
    base_url = settings.public_base_url or str(request.base_url).rstrip("/")
    return CatalogueService(repository, base_url)


@lru_cache
def get_chat_model() -> ChatModel | None:
    """The model AI_PROVIDER names; None means the offline planner answers."""
    match settings.ai_provider:
        case "claude":
            key = settings.anthropic_api_key
            return claude.ClaudeChatModel(
                api_key=key.get_secret_value() if key else None,
                model=settings.ai_model or claude.DEFAULT_MODEL,
                effort=settings.ai_effort,
            )
        case "gemini":
            if settings.gemini_api_key is None:
                logger.error("gemini_not_configured: set GEMINI_API_KEY; using offline chat")
                return None
            return gemini.GeminiChatModel(
                api_key=settings.gemini_api_key.get_secret_value(),
                model=settings.ai_model or gemini.DEFAULT_MODEL,
                effort=settings.ai_effort,
            )
        case _:
            return None


@lru_cache
def get_chat_limiter() -> RateLimiter:
    return RateLimiter(
        (Limit(settings.chat_per_minute, 60), Limit(settings.chat_per_day, 24 * 60 * 60)),
        "You've sent a lot of messages. Please wait a little and try again.",
    )


# Each user's own data: in Firestore, or in memory with DATA_STORE=memory. Tests
# replace them.


@lru_cache
def get_wishlist_store() -> WishlistStore:
    if settings.data_store == "firestore":
        return FirestoreWishlist(get_async_firestore())
    return MemoryWishlist()


@lru_cache
def get_notification_store() -> NotificationStore:
    if settings.data_store == "firestore":
        return FirestoreNotifications(get_async_firestore())
    return MemoryNotifications()


@lru_cache
def get_gateway() -> PaymentGateway:
    """The payment provider PAYMENT_PROVIDER names. Tests replace it."""
    if settings.payment_provider == "razorpay":
        from app.integrations.payments.razorpay import RazorpayGateway

        assert settings.razorpay_key_id and settings.razorpay_key_secret  # checked by Settings
        assert settings.razorpay_webhook_secret
        return RazorpayGateway(
            settings.razorpay_key_id,
            settings.razorpay_key_secret.get_secret_value(),
            settings.razorpay_webhook_secret.get_secret_value(),
        )
    from app.integrations.payments.mock import MockGateway

    logger.warning("payments_mocked: no money moves; set PAYMENT_PROVIDER")
    return MockGateway()


@lru_cache
def get_file_storage() -> FileStorage:
    """Where uploaded files live (FILE_STORAGE). Tests replace it."""
    if settings.file_storage == "firebase":
        from firebase_admin import storage

        from app.core.firebase import get_firebase_app
        from app.integrations.storage.firebase import FirebaseFileStorage

        bucket = storage.bucket(settings.firebase_storage_bucket, app=get_firebase_app())
        return FirebaseFileStorage(bucket)
    from pathlib import Path

    from app.integrations.storage.local import LocalFileStorage

    secret = settings.file_url_secret
    return LocalFileStorage(
        Path(settings.local_storage_dir),
        secret.get_secret_value() if secret else secrets.token_hex(16),
    )


Today = Annotated[date, Depends(get_today)]
Catalogue = Annotated[CatalogueService, Depends(get_catalogue_service)]
Wishlist = Annotated[WishlistStore, Depends(get_wishlist_store)]
Notifications = Annotated[NotificationStore, Depends(get_notification_store)]
Now = Annotated[datetime, Depends(get_now)]
Gateway = Annotated[PaymentGateway, Depends(get_gateway)]
Files = Annotated[FileStorage, Depends(get_file_storage)]


def get_booking_service(
    docs: Store, catalogue: Catalogue, now: Now, today: Today
) -> "BookingService":
    from app.features.room_booking.service import BookingService

    return BookingService(docs, catalogue, now=now, today=today, tax_slabs=settings.room_tax_slabs)


def get_payment_service(
    docs: Store, gateway: Gateway, notifications: Notifications, now: Now
) -> "PaymentService":
    from app.features.payments.service import PaymentService

    return PaymentService(docs, gateway, notifications, now=now)


def require_role(*allowed_roles: Role) -> Callable[..., Awaitable[AuthenticatedUser]]:
    async def check_role(
        user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ) -> AuthenticatedUser:
        if not any(role in user["roles"] for role in allowed_roles):
            raise ApiError(403, "forbidden", "Your account isn't allowed to do this.")
        return user

    return check_role
