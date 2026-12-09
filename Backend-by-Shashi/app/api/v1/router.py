from fastapi import APIRouter

from app.api.v1.routes import health
from app.core.config import settings
from app.features.admin.router import router as admin_router
from app.features.ai_assistant.router import history_router as chat_history_router
from app.features.ai_assistant.router import router as ai_assistant_router
from app.features.authentication.router import router as authentication_router
from app.features.hotel_details.router import router as hotel_details_router
from app.features.hotel_search.router import router as hotel_search_router
from app.features.location_preferences.router import router as location_preferences_router
from app.features.notifications.router import router as notifications_router
from app.features.offers.router import router as offers_router
from app.features.payments.router import dev_router as dev_payments_router
from app.features.payments.router import internal_router
from app.features.payments.router import router as payments_router
from app.features.reviews.router import admin_router as reviews_admin_router
from app.features.reviews.router import router as reviews_router
from app.features.room_booking.router import quotes_router
from app.features.room_booking.router import router as room_booking_router
from app.features.suppliers.router import router as supplier_router
from app.features.tours.router import router as tours_router
from app.features.user_profile.router import router as user_profile_router
from app.features.user_profile.router import wishlist_router

api_router = APIRouter()

# Keep static search routes registered before /hotels/{hotel_id} routes.
api_router.include_router(hotel_search_router, tags=["hotel-search"])
api_router.include_router(location_preferences_router, tags=["homepage"])
api_router.include_router(offers_router, tags=["homepage"])
api_router.include_router(hotel_details_router, tags=["hotel-details"])
api_router.include_router(tours_router, tags=["tours"])
api_router.include_router(reviews_router, tags=["reviews"])
api_router.include_router(quotes_router, tags=["bookings"])
api_router.include_router(room_booking_router, tags=["bookings"])
api_router.include_router(payments_router, tags=["payments"])
api_router.include_router(ai_assistant_router, tags=["ai-chat"])
api_router.include_router(chat_history_router, tags=["ai-chat"])
api_router.include_router(authentication_router, tags=["accounts"])
api_router.include_router(user_profile_router, tags=["accounts"])
api_router.include_router(wishlist_router, tags=["wishlist"])
api_router.include_router(notifications_router, tags=["notifications"])
api_router.include_router(supplier_router, tags=["supplier-portal"])
api_router.include_router(admin_router, tags=["admin-portal"])
api_router.include_router(reviews_admin_router, tags=["admin-portal"])
api_router.include_router(health.router, tags=["health"])
api_router.include_router(internal_router)
if settings.app_env != "production":
    api_router.include_router(dev_payments_router, tags=["development"])
