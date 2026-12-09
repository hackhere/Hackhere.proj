"""Catalogue rules shared by hotel search and hotel details.

Search and details both price rooms here, so a search card and the details page
always show the same price for the same stay.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.core.errors import invalid_request, not_found
from app.features.hotel_details.repository import (
    CatalogueRepository,
    HotelRecord,
    PhotoRecord,
    RoomType,
)
from app.features.hotel_details.schemas import (
    Availability,
    HotelDetails,
    Location,
    Photo,
    Room,
    RoomFloor,
    RoomLayout,
    RoomUnitOut,
)
from app.features.room_booking.cancellation import Policy, policy_text
from app.schemas.common import AMENITY_ORDER, Hotel, HotelSuggestion

MAX_ROOMS = 6
MAX_GUESTS = 12
# The last check-out date that can be booked, counted from today.
BOOKING_HORIZON_DAYS = 395


@dataclass(frozen=True)
class Stay:
    check_in: date
    check_out: date
    rooms: int
    guests: int

    @property
    def nights(self) -> list[date]:
        count = (self.check_out - self.check_in).days
        return [self.check_in + timedelta(days=offset) for offset in range(count)]


def validate_stay(check_in: date, check_out: date, rooms: int, guests: int, today: date) -> Stay:
    """The contract's date and guest rules. Ranges for rooms and guests are checked
    by the request models; these are the rules that compare values."""
    if check_in < today:
        raise invalid_request("checkIn can't be in the past.", field="checkIn")
    if check_out <= check_in:
        raise invalid_request("checkOut must be after checkIn.", field="checkOut")
    if check_out > today + timedelta(days=BOOKING_HORIZON_DAYS):
        raise invalid_request(
            f"checkOut can be at most {BOOKING_HORIZON_DAYS} days from today.", field="checkOut"
        )
    if guests < rooms:
        raise invalid_request("Every room needs at least one guest.", field="guests")
    return Stay(check_in, check_out, rooms, guests)


def paise_to_rupees(paise: Decimal | int) -> int:
    return int((Decimal(paise) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class RoomPrice:
    room: RoomType
    # Rupees for one room: the average over the stay, or the usual price without one.
    price_per_night: int
    availability: Availability | None


class CatalogueService:
    def __init__(self, repository: CatalogueRepository, public_base_url: str) -> None:
        self.repository = repository
        self._media_url = f"{public_base_url}/media/"

    # Reading

    def published_hotels(self) -> list[HotelRecord]:
        return list(self.repository.list_hotels())

    def get_hotel(self, hotel_id: str) -> HotelRecord:
        hotel = self.repository.get_hotel(hotel_id)
        if hotel is None:
            raise not_found("This hotel isn't listed.")
        return hotel

    # Prices

    def usual_price(self, room: RoomType) -> int:
        return paise_to_rupees(room.base_price_paise)

    def usual_hotel_price(self, hotel: HotelRecord) -> int:
        """The cheapest room's usual price, for cards shown without dates."""
        return min(self.usual_price(room) for room in hotel.rooms)

    def price_room(self, room: RoomType, stay: Stay | None) -> RoomPrice:
        if stay is None:
            return RoomPrice(room, self.usual_price(room), None)

        prices: list[int] = []
        free_every_night = True
        for night in stay.nights:
            price = self.repository.nightly_price_paise(room, night)
            free = self.repository.rooms_free(room, night)
            if price is None or free is None or free < stay.rooms:
                free_every_night = False
            if price is not None:
                prices.append(price)

        if len(prices) == len(stay.nights):
            average = paise_to_rupees(Decimal(sum(prices)) / len(prices))
        else:
            average = self.usual_price(room)

        if room.max_guests * stay.rooms < stay.guests:
            availability = Availability.TOO_SMALL
        elif not free_every_night:
            availability = Availability.SOLD_OUT
        else:
            availability = Availability.AVAILABLE
        return RoomPrice(room, average, availability)

    def price_rooms(self, hotel: HotelRecord, stay: Stay | None) -> list[RoomPrice]:
        """Available rooms first, then cheapest first."""
        priced = [self.price_room(room, stay) for room in hotel.rooms]
        return sorted(
            priced,
            key=lambda p: (
                p.availability not in (None, Availability.AVAILABLE),
                p.price_per_night,
                p.room.id,
            ),
        )

    def stay_price(self, hotel: HotelRecord, stay: Stay) -> int | None:
        """The cheapest room that can take the whole stay, or None if none can."""
        prices = [
            p.price_per_night
            for p in (self.price_room(room, stay) for room in hotel.rooms)
            if p.availability is Availability.AVAILABLE
        ]
        return min(prices) if prices else None

    # Response building

    def image_url(self, photo: PhotoRecord) -> str:
        if photo.image.startswith(("http://", "https://")):
            return photo.image
        return self._media_url + photo.image

    def _photos(self, photos: tuple[PhotoRecord, ...]) -> list[Photo]:
        return [Photo(image_url=self.image_url(p), caption=p.caption) for p in photos]

    def to_hotel(self, hotel: HotelRecord, price_per_night: int) -> Hotel:
        return Hotel(
            id=hotel.id,
            name=hotel.name,
            area=hotel.area,
            city=hotel.city,
            rating=hotel.rating,
            review_count=hotel.review_count,
            price_per_night=price_per_night,
            amenities=[a for a in AMENITY_ORDER if a in hotel.amenities],
            image_url=self.image_url(hotel.photos[0]),
        )

    def to_suggestion(self, hotel: HotelRecord) -> HotelSuggestion:
        """A chat card; the price is the usual one, since chat has no dates."""
        return HotelSuggestion(
            id=hotel.id,
            name=hotel.name,
            area=hotel.area,
            city=hotel.city,
            rating=hotel.rating,
            price_per_night=self.usual_hotel_price(hotel),
            image_url=self.image_url(hotel.photos[0]),
        )

    def details(self, hotel_id: str, stay: Stay | None) -> HotelDetails:
        hotel = self.get_hotel(hotel_id)
        rooms = self.price_rooms(hotel, stay)
        if stay is None:
            price = self.usual_hotel_price(hotel)
        else:
            available = [
                p.price_per_night for p in rooms if p.availability is Availability.AVAILABLE
            ]
            price = min(available) if available else min(p.price_per_night for p in rooms)
        card = self.to_hotel(hotel, price)
        return HotelDetails(
            **card.model_dump(by_alias=False),
            address=hotel.address,
            location=Location(latitude=hotel.latitude, longitude=hotel.longitude),
            description=hotel.description,
            photos=self._photos(hotel.photos),
            check_in_time=hotel.check_in_time,
            check_out_time=hotel.check_out_time,
            policies=list(hotel.policies),
            has360=hotel.has_360,
            has3d=hotel.has_3d,
            rooms=[self.to_room(p) for p in rooms],
        )

    def to_room(self, p: RoomPrice) -> Room:
        return Room(
            id=p.room.id,
            name=p.room.name,
            description=p.room.description,
            max_guests=p.room.max_guests,
            beds=p.room.beds,
            photos=self._photos(p.room.photos),
            price_per_night=p.price_per_night,
            availability=p.availability,
            refundable=p.room.refundable,
            cancellation_policy=policy_text(
                Policy(
                    p.room.refundable,
                    p.room.free_cancellation_hours,
                    p.room.late_cancellation_nights,
                )
            ),
        )

    def layout(self, hotel_id: str, room_id: str, stay: Stay | None, taken: set[str]) -> RoomLayout:
        """Where one room type's numbered rooms are. With a stay, a room is free when
        the type can take the stay and nobody picked that room for any of its nights;
        `taken` lists those. Without one, every room shows as free."""
        hotel = self.get_hotel(hotel_id)
        room = next((r for r in hotel.rooms if r.id == room_id), None)
        if room is None:
            raise not_found("This hotel doesn't offer that room.")
        if not room.units or hotel.floors is None:
            raise not_found("This hotel assigns these rooms itself; there's no floor plan.")
        priced = self.price_room(room, stay)
        bookable = priced.availability in (None, Availability.AVAILABLE)
        floors: dict[int, list[RoomUnitOut]] = {}
        for unit in room.units:
            floors.setdefault(unit.floor, []).append(
                RoomUnitOut(number=unit.number, available=bookable and unit.number not in taken)
            )
        return RoomLayout(
            hotel_id=hotel.id,
            hotel_name=hotel.name,
            room=self.to_room(priced),
            floor_count=hotel.floors,
            floors=[RoomFloor(number=n, rooms=floors[n]) for n in sorted(floors)],
        )
