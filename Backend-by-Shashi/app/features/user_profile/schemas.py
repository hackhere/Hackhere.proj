"""The user, profile editing and the wishlist (API contract sections 6a.2, 6b and 7.3)."""

from app.schemas.common import ApiModel, Hotel
from app.schemas.validation import FullName, Phone


class User(ApiModel):
    """Contract section 7.3. Never includes a password."""

    id: str
    full_name: str
    email: str
    phone: str


class UserResponse(ApiModel):
    user: User


class UpdateProfileRequest(ApiModel):
    """PATCH /v1/me. The app sends both fields every time; the email can't change here."""

    full_name: FullName
    phone: Phone


class WishlistResponse(ApiModel):
    """GET /v1/wishlist: most recently saved first, at the usual price."""

    hotels: list[Hotel]
