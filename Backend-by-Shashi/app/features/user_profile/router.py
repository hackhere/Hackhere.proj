"""The logged-in user's account (API contract section 6b) and wishlist (section 6a.2)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.errors import ApiError, not_found
from app.core.security import CurrentUser, get_identity
from app.deps import Catalogue, Notifications, Now, Store, Today, Wishlist
from app.features.ai_assistant import history as chat_history
from app.features.authentication.identity import IdentityProvider
from app.features.authentication.service import account_errors, to_user
from app.features.hotel_details.catalogue_store import catalogue_changed
from app.features.reviews import repository as reviews
from app.features.room_booking import repository as bookings
from app.features.room_booking.repository import BookingState, deleted_owner
from app.features.user_profile.schemas import UpdateProfileRequest, UserResponse, WishlistResponse

router = APIRouter(prefix="/me")
wishlist_router = APIRouter(prefix="/wishlist")

Identity = Annotated[IdentityProvider, Depends(get_identity)]


@router.get("", response_model=UserResponse)
async def read_me(user: CurrentUser, identity: Identity) -> UserResponse:
    """The logged-in user. Not in the contract yet: lets the app check a saved login."""
    with account_errors():
        account = await identity.get_account(user["uid"])
    if account is None:
        raise ApiError(401, "unauthorized", "Log in again.")
    return UserResponse(user=to_user(account))


@router.patch("", response_model=UserResponse)
async def update_me(
    body: UpdateProfileRequest, user: CurrentUser, identity: Identity
) -> UserResponse:
    """Change the name and phone number. The email can't change here."""
    with account_errors():
        account = await identity.update_account(
            user["uid"], full_name=body.full_name, phone=body.phone
        )
    return UserResponse(user=to_user(account))


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={409: {"description": "An upcoming paid stay must be cancelled first"}},
)
async def delete_me(
    user: CurrentUser,
    identity: Identity,
    wishlist: Wishlist,
    notifications: Notifications,
    docs: Store,
    today: Today,
    now: Now,
) -> Response:
    """Delete the account and what belongs to it; its tokens stop working at once.

    Refused (`409 has_active_bookings`) while a paid stay is still to come: cancel it
    first. Unpaid bookings are released. Past bookings are kept, as tax law requires,
    but no longer linked to the person: their owner and guest name are removed. Reviews
    stay too, under "Former guest" and without the account.
    """
    uid = user["uid"]
    records = await bookings.bookings_for_user(docs, uid)
    if any(b.state is BookingState.CONFIRMED and b.check_out > today for b in records):
        raise ApiError(
            409,
            "has_active_bookings",
            "Cancel your upcoming bookings before deleting your account.",
        )
    with account_errors():
        await identity.delete_account(uid)
    for record in records:
        if record.state is BookingState.PENDING_PAYMENT:
            await bookings.release_hold(docs, record.id, now=now, note="Account deleted.")
            catalogue_changed(docs)
        await bookings.update_booking(docs, record.id, uid=deleted_owner(uid), guest_name=None)
    await reviews.forget_author(docs, uid, deleted_owner(uid))
    await wishlist.forget_user(uid)
    await notifications.forget_user(uid)
    await chat_history.forget_user(docs, uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@wishlist_router.get("", response_model=WishlistResponse)
async def read_wishlist(
    user: CurrentUser, wishlist: Wishlist, catalogue: Catalogue
) -> WishlistResponse:
    """Saved hotels, most recently saved first, at their usual price. A saved hotel
    that is no longer listed is left out."""
    hotels = []
    for hotel_id in await wishlist.saved(user["uid"]):
        hotel = catalogue.repository.get_hotel(hotel_id)
        if hotel is not None:
            hotels.append(catalogue.to_hotel(hotel, catalogue.usual_hotel_price(hotel)))
    return WishlistResponse(hotels=hotels)


@wishlist_router.put("/{hotel_id}", status_code=status.HTTP_204_NO_CONTENT)
async def save_hotel(
    hotel_id: str, user: CurrentUser, wishlist: Wishlist, catalogue: Catalogue
) -> Response:
    """Save a hotel. Saving it again is harmless."""
    catalogue.get_hotel(hotel_id)  # 404 for an unknown hotel
    await wishlist.save(user["uid"], hotel_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@wishlist_router.delete("/{hotel_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_hotel(
    hotel_id: str, user: CurrentUser, wishlist: Wishlist, catalogue: Catalogue
) -> Response:
    """Remove a saved hotel. Removing it again is harmless. A hotel that left the
    catalogue can still be removed if it was saved."""
    listed = catalogue.repository.get_hotel(hotel_id) is not None
    if not listed and not await wishlist.has(user["uid"], hotel_id):
        raise not_found("This hotel isn't listed.")
    await wishlist.remove(user["uid"], hotel_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
