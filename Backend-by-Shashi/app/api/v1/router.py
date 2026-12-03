from fastapi import APIRouter

from app.features.ai_assistant.router import router as ai_assistant_router
from app.features.hotel_3d.router import router as hotel_3d_router
from app.features.hotel_details.router import router as hotel_details_router
from app.features.hotel_search.router import router as hotel_search_router
from app.features.location_preferences.router import router as location_preferences_router
from app.features.room_booking.router import router as room_booking_router
from app.features.room_panorama.router import router as room_panorama_router
from app.features.user_profile.router import router as user_profile_router
from app.api.v1.routes import health, users

api_router = APIRouter()

# Keep static search routes registered before /hotels/{hotel_id} routes.
api_router.include_router(hotel_search_router, tags=["hotel-search"])
api_router.include_router(location_preferences_router, tags=["location-preferences"])
api_router.include_router(hotel_details_router, tags=["hotel-details"])
api_router.include_router(hotel_3d_router, tags=["hotel-3d"])
api_router.include_router(room_panorama_router, tags=["room-panoramas"])
api_router.include_router(room_booking_router, tags=["bookings"])
api_router.include_router(ai_assistant_router, tags=["ai-assistant"])
api_router.include_router(user_profile_router, tags=["user-profile"])
api_router.include_router(health.router, tags=["health"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
