"""Supplier rules: drafts and what goes live, the rates calendar, uploads and tours.

Every query is limited to the caller's organisation in the code that reads it: a
hotel, upload or tour of another organisation answers `404 not_found`.
"""

import secrets
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Any

from app.core import media
from app.core.documents import Data, Documents, Tx, dump, load
from app.core.errors import ApiError, invalid_request, not_found
from app.features.hotel_details.catalogue_store import (
    catalogue_changed,
    empty_night,
    hotel_doc,
    hotel_path,
    night_path,
    room_doc,
    room_path,
    units_taken,
)
from app.features.hotel_details.repository import HotelRecord, PhotoRecord, RoomType, RoomUnit
from app.features.hotel_details.service import CatalogueService, paise_to_rupees
from app.features.staff.repository import OrgRecord, RegionRecord, regions
from app.features.suppliers import repository as store
from app.features.suppliers.repository import (
    UPLOAD_PREFIX,
    DraftRecord,
    HotelContent,
    ReviewStatus,
    RoomContent,
    UploadRecord,
    UploadStatus,
)
from app.features.suppliers.schemas import (
    HotelContentIn,
    HotelContentOut,
    PhotoIn,
    PhotoOut,
    RoomOut,
    UnitIn,
)
from app.integrations.storage.files import FileStorage

UPLOAD_MINUTES = 15
MAX_CALENDAR_NIGHTS = 366


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


def conflict(code: str, message: str) -> ApiError:
    return ApiError(409, code, message)


def version_conflict() -> ApiError:
    return conflict("version_conflict", "This was changed meanwhile. Load it again.")


# Content: API <-> records


def _photo_ref(photo: PhotoIn) -> PhotoRecord:
    if photo.file.startswith("upl_"):
        return PhotoRecord(UPLOAD_PREFIX + photo.file, photo.caption)
    return PhotoRecord(photo.file, photo.caption)


def content_from_request(body: HotelContentIn, live_rooms: set[str]) -> HotelContent:
    rooms = []
    for room in body.rooms:
        room_id = room.id or new_id("rm")
        if room.id is not None and room.id not in live_rooms and not room.id.startswith("rm_"):
            raise invalid_request("Unknown room id.", field="rooms")
        rooms.append(
            RoomContent(
                id=room_id,
                name=room.name,
                description=room.description,
                max_guests=room.max_guests,
                beds=room.beds,
                total_rooms=room.total_rooms,
                base_price_paise=room.price_per_night * 100,
                weekend_price_paise=(
                    room.weekend_price_per_night * 100 if room.weekend_price_per_night else None
                ),
                refundable=room.refundable,
                free_cancellation_hours=room.free_cancellation_hours,
                late_cancellation_nights=room.late_cancellation_nights,
                photos=tuple(_photo_ref(p) for p in room.photos),
                units=tuple(RoomUnit(u.number.upper(), u.floor) for u in room.units),
            )
        )
    if len({r.id for r in rooms}) != len(rooms):
        raise invalid_request("Each room type needs its own id.", field="rooms")
    check_units(rooms, body.floors)
    return HotelContent(
        name=body.name,
        area=body.area,
        city=body.city.strip(),
        address=body.address,
        latitude=body.location.latitude,
        longitude=body.location.longitude,
        description=body.description,
        amenities=tuple(dict.fromkeys(body.amenities)),
        photos=tuple(_photo_ref(p) for p in body.photos),
        check_in_time=body.check_in_time,
        check_out_time=body.check_out_time,
        policies=tuple(body.policies),
        rooms=tuple(rooms),
        floors=body.floors,
    )


def check_units(rooms: Sequence[RoomContent], floors: int | None) -> None:
    """Numbered rooms: one for each room of the type, each number once in the hotel, and
    on a floor the building has."""
    numbers = [u.number for r in rooms for u in r.units]
    if not numbers:
        return
    if floors is None:
        raise invalid_request("Say how many floors the building has.", field="floors")
    for room in rooms:
        if room.units and len(room.units) != room.total_rooms:
            raise invalid_request(
                f"{room.name} has {room.total_rooms} rooms but {len(room.units)} room numbers.",
                field="rooms",
            )
        high = max((u.floor for u in room.units), default=0)
        if high > floors:
            raise invalid_request(
                f"{room.name} has a room on floor {high}, above the top floor.", field="rooms"
            )
    repeated = sorted({n for n in numbers if numbers.count(n) > 1})
    if repeated:
        raise invalid_request(f"Room {repeated[0]} is listed twice.", field="rooms")


def _photo_out(photo: PhotoRecord, catalogue: CatalogueService, links: dict[str, str]) -> PhotoOut:
    if photo.image.startswith(UPLOAD_PREFIX):
        upload_id = photo.image.removeprefix(UPLOAD_PREFIX)
        return PhotoOut(
            file=upload_id,
            caption=photo.caption,
            image_url=catalogue.image_url(PhotoRecord(links.get(upload_id, ""))),
        )
    return PhotoOut(file=photo.image, caption=photo.caption, image_url=catalogue.image_url(photo))


async def content_out(
    content: HotelContent,
    catalogue: CatalogueService,
    docs: Documents,
    files: FileStorage,
    now: datetime,
) -> HotelContentOut:
    """The draft for its supplier, with short-lived links to photos not yet approved."""
    links: dict[str, str] = {}
    pending = [
        p.image.removeprefix(UPLOAD_PREFIX)
        for p in (*content.photos, *(p for r in content.rooms for p in r.photos))
        if p.image.startswith(UPLOAD_PREFIX)
    ]
    for upload_id in pending:
        upload = await store.get_upload(docs, upload_id)
        if upload is not None:
            links[upload_id] = await files.private_link(upload.path, now + timedelta(minutes=15))
    return HotelContentOut(
        name=content.name,
        area=content.area,
        city=content.city,
        address=content.address,
        location={"latitude": content.latitude, "longitude": content.longitude},
        description=content.description,
        amenities=list(content.amenities),
        photos=[_photo_out(p, catalogue, links) for p in content.photos],
        check_in_time=content.check_in_time,
        check_out_time=content.check_out_time,
        policies=list(content.policies),
        rooms=[
            RoomOut(
                id=r.id,
                name=r.name,
                description=r.description,
                max_guests=r.max_guests,
                beds=r.beds,
                total_rooms=r.total_rooms,
                price_per_night=paise_to_rupees(r.base_price_paise),
                weekend_price_per_night=(
                    paise_to_rupees(r.weekend_price_paise) if r.weekend_price_paise else None
                ),
                refundable=r.refundable,
                free_cancellation_hours=r.free_cancellation_hours,
                late_cancellation_nights=r.late_cancellation_nights,
                photos=[_photo_out(p, catalogue, links) for p in r.photos],
                units=[UnitIn(number=u.number, floor=u.floor) for u in r.units],
            )
            for r in content.rooms
        ],
        floors=content.floors,
    )


def content_from_hotel(hotel: HotelRecord) -> HotelContent:
    return HotelContent(
        name=hotel.name,
        area=hotel.area,
        city=hotel.city,
        address=hotel.address,
        latitude=hotel.latitude,
        longitude=hotel.longitude,
        description=hotel.description,
        amenities=hotel.amenities,
        photos=hotel.photos,
        check_in_time=hotel.check_in_time,
        check_out_time=hotel.check_out_time,
        policies=hotel.policies,
        rooms=tuple(
            RoomContent(
                id=r.id,
                name=r.name,
                description=r.description,
                max_guests=r.max_guests,
                beds=r.beds,
                total_rooms=r.total_rooms,
                base_price_paise=r.base_price_paise,
                weekend_price_paise=r.weekend_price_paise,
                refundable=r.refundable,
                free_cancellation_hours=r.free_cancellation_hours,
                late_cancellation_nights=r.late_cancellation_nights,
                photos=r.photos,
                units=r.units,
            )
            for r in hotel.rooms
        ),
        floors=hotel.floors,
    )


# Checks


async def check_city(docs: Documents, org: OrgRecord, city: str) -> None:
    allowed = {c for r in await regions(docs) if r.id in org.region_ids for c in r.cities}
    if city not in allowed:
        raise invalid_request(
            "This city isn't in a region your organisation is approved for.", field="city"
        )


def _upload_ids(content: HotelContent) -> list[str]:
    photos = (*content.photos, *(p for r in content.rooms for p in r.photos))
    return [
        p.image.removeprefix(UPLOAD_PREFIX) for p in photos if p.image.startswith(UPLOAD_PREFIX)
    ]


async def check_uploads(docs: Documents, org_id: str, content: HotelContent) -> None:
    for upload_id in _upload_ids(content):
        upload = await store.get_upload(docs, upload_id)
        if upload is None or upload.org_id != org_id:
            raise invalid_request(f"Unknown upload {upload_id}.", field="photos")
        if upload.status is not UploadStatus.READY or upload.kind != "photo":
            raise invalid_request(f"Upload {upload_id} isn't a checked photo.", field="photos")


def check_complete(content: HotelContent) -> None:
    if not content.photos:
        raise invalid_request("Add at least one photo of the hotel.", field="photos")
    if not content.rooms:
        raise invalid_request("Add at least one room type.", field="rooms")


# Going live (run when a reviewer approves)


async def _future_taken(docs: Documents, hotel_id: str, room_id: str, today: date) -> list[Data]:
    found = await docs.query(
        f"{room_path(hotel_id, room_id)}/nights", where=[("date", ">=", today.isoformat())]
    )
    return [d.data for d in found if int(d.data.get("booked") or 0) + int(d.data.get("held") or 0)]


async def publish_files(docs: Documents, files: FileStorage, draft: DraftRecord) -> HotelContent:
    """Copies the draft's new photos to their public, never-changing place. Copying
    again is harmless, so a failed approval can simply be retried."""
    published: dict[str, str] = {}
    for upload_id in _upload_ids(draft.content):
        upload = await store.get_upload(docs, upload_id)
        if upload is None or upload.status is not UploadStatus.READY:
            raise conflict("upload_missing", f"Upload {upload_id} is missing.")
        extension = media.EXTENSIONS[upload.content_type]
        target = f"published/hotels/{draft.hotel_id}/{upload.id}.{extension}"
        await files.copy(upload.path, target)
        published[UPLOAD_PREFIX + upload_id] = files.public_link(target)

    def resolve(photos: tuple[PhotoRecord, ...]) -> tuple[PhotoRecord, ...]:
        return tuple(replace(p, image=published.get(p.image, p.image)) for p in photos)

    content = draft.content
    return replace(
        content,
        photos=resolve(content.photos),
        rooms=tuple(replace(r, photos=resolve(r.photos)) for r in content.rooms),
    )


async def go_live(
    docs: Documents,
    tx_extra: Callable[[Tx], Awaitable[None]],
    *,
    draft: DraftRecord,
    content: HotelContent,
    org: OrgRecord | None,
    today: date,
) -> None:
    """Writes the approved content as the live hotel in one transaction with
    `await tx_extra(tx)`, which may read (to re-check the draft) and then write (the
    draft's new status and the audit entry). It runs after this function's reads and
    before its writes. Rooms with bookings to come can't be removed, nor cut below
    what's booked on any night."""
    live_rooms = [d.id for d in await docs.query(f"{hotel_path(draft.hotel_id)}/rooms")]
    kept = {r.id for r in content.rooms}
    nights: dict[str, list[Data]] = {}
    for room_id in set(live_rooms) | kept:
        nights[room_id] = await _future_taken(docs, draft.hotel_id, room_id, today)

    async def attempt(tx: Tx) -> None:
        current = await tx.get(hotel_path(draft.hotel_id))
        rooms = await tx.get_many([room_path(draft.hotel_id, r) for r in live_rooms])
        fresh = {
            room_id: await tx.get_many(
                [night_path(draft.hotel_id, room_id, date.fromisoformat(n["date"])) for n in found]
            )
            for room_id, found in nights.items()
        }
        for room_id, found in fresh.items():
            taken = [
                (n["date"], int(n.get("booked") or 0) + int(n.get("held") or 0))
                for n in found
                if n is not None
            ]
            room = next((r for r in content.rooms if r.id == room_id), None)
            if room is None and any(count for _, count in taken):
                raise conflict(
                    "rooms_in_use", "A room type with bookings to come can't be removed."
                )
            if room is not None:
                kept_numbers = {u.number for u in room.units}
                gone = sorted(units_taken([n for n in found if n is not None]) - kept_numbers)
                if gone:
                    raise conflict(
                        "rooms_in_use",
                        f"Room {gone[0]} of {room.name} is booked; keep its number.",
                    )
                for day, count in taken:
                    special = next((n for n in found if n is not None and n["date"] == day), None)
                    if special and special.get("rooms") is not None:
                        continue  # that night has its own room count
                    if count > room.total_rooms:
                        raise conflict(
                            "below_booked",
                            f"{room.name} has {count} rooms booked on {day}.",
                        )
        await tx_extra(tx)
        hotel = HotelRecord(
            id=draft.hotel_id,
            name=content.name,
            area=content.area,
            city=content.city,
            rating=float((current or {}).get("rating", 0.0)),
            review_count=int((current or {}).get("review_count", 0)),
            amenities=content.amenities,
            address=content.address,
            latitude=content.latitude,
            longitude=content.longitude,
            description=content.description,
            photos=content.photos,
            check_in_time=content.check_in_time,
            check_out_time=content.check_out_time,
            policies=content.policies,
            rooms=tuple(
                RoomType(
                    id=r.id,
                    name=r.name,
                    max_guests=r.max_guests,
                    beds=r.beds,
                    total_rooms=r.total_rooms,
                    base_price_paise=r.base_price_paise,
                    refundable=r.refundable,
                    description=r.description,
                    weekend_price_paise=r.weekend_price_paise,
                    free_cancellation_hours=r.free_cancellation_hours,
                    late_cancellation_nights=r.late_cancellation_nights,
                    photos=r.photos,
                    units=r.units,
                )
                for r in content.rooms
            ),
            floors=content.floors if any(r.units for r in content.rooms) else None,
            published=True,
            org_id=draft.org_id,
            suspended=bool(org and org.suspended),
            has_360=bool((current or {}).get("has_360")),
            has_3d=bool((current or {}).get("has_3d")),
        )
        tx.set(hotel_path(hotel.id), hotel_doc(hotel))
        for position, room_type in enumerate(hotel.rooms):
            tx.set(room_path(hotel.id, room_type.id), room_doc(room_type, position))
        for room_id, data in zip(live_rooms, rooms, strict=True):
            if room_id not in kept and data is not None:
                tx.delete(room_path(hotel.id, room_id))

    await docs.run(attempt)
    catalogue_changed(docs)


# Rates and availability


async def calendar(
    docs: Documents, hotel_id: str, room_id: str, start: date, end: date
) -> list[dict[str, Any]]:
    room = await docs.get(room_path(hotel_id, room_id))
    if room is None:
        raise not_found("No such room.")
    days = [start + timedelta(days=i) for i in range((end - start).days)]
    nights = await docs.get_many([night_path(hotel_id, room_id, d) for d in days])
    rooms = load(RoomType, {k: v for k, v in room.items() if k != "position"})
    out = []
    for day, night in zip(days, nights, strict=True):
        n = night or empty_night(hotel_id, room_id, day)
        weekend = rooms.weekend_price_paise is not None and day.weekday() in (4, 5)
        usual = rooms.weekend_price_paise if weekend else rooms.base_price_paise
        out.append(
            {
                "date": day,
                "price": paise_to_rupees(
                    n["pricePaise"] if n.get("pricePaise") is not None else usual or 0
                ),
                "rooms": n["rooms"] if n.get("rooms") is not None else rooms.total_rooms,
                "booked": int(n.get("booked") or 0),
                "held": int(n.get("held") or 0),
                "closed": bool(n.get("closed")),
            }
        )
    return out


async def change_calendar(
    docs: Documents,
    hotel_id: str,
    room_id: str,
    days: Sequence[date],
    *,
    price_paise: int | None,
    reset_price: bool,
    rooms: int | None,
    reset_rooms: bool,
    closed: bool | None,
) -> None:
    """Changes these nights in one transaction. Rooms for sale can't go below rooms
    already booked or held on any of them."""
    paths = [night_path(hotel_id, room_id, d) for d in days]

    async def attempt(tx: Tx) -> None:
        room = await tx.get(room_path(hotel_id, room_id))
        if room is None:
            raise not_found("No such room.")
        nights = await tx.get_many(paths)
        updated = []
        for day, path, night in zip(days, paths, nights, strict=True):
            n = night or empty_night(hotel_id, room_id, day)
            taken = int(n.get("booked") or 0) + int(n.get("held") or 0)
            if rooms is not None and rooms < taken:
                raise conflict(
                    "below_booked", f"{taken} rooms are already booked on {day.isoformat()}."
                )
            if reset_rooms and room["total_rooms"] < taken:
                raise conflict(
                    "below_booked", f"{taken} rooms are already booked on {day.isoformat()}."
                )
            changes: Data = {}
            if price_paise is not None:
                changes["pricePaise"] = price_paise
            if reset_price:
                changes["pricePaise"] = None
            if rooms is not None:
                changes["rooms"] = rooms
            if reset_rooms:
                changes["rooms"] = None
            if closed is not None:
                changes["closed"] = closed
            updated.append((path, n | changes))
        for path, data in updated:
            tx.set(path, data)

    await docs.run(attempt)
    catalogue_changed(docs)


# Uploads


async def create_upload(
    docs: Documents,
    files: FileStorage,
    *,
    org_id: str,
    uid: str,
    kind: media.Kind,
    content_type: str,
    size_bytes: int,
    now: datetime,
) -> tuple[UploadRecord, Any]:
    if content_type not in media.CONTENT_TYPES[kind]:
        allowed = ", ".join(media.CONTENT_TYPES[kind])
        raise invalid_request(f"A {kind} must be one of: {allowed}.", field="contentType")
    if size_bytes > media.MAX_BYTES[kind]:
        raise invalid_request(
            f"A {kind} can be at most {media.MAX_BYTES[kind] // media.MB} MB.", field="sizeBytes"
        )
    upload_id = new_id("upl")
    upload = UploadRecord(
        id=upload_id,
        org_id=org_id,
        uid=uid,
        kind=kind,
        path=f"uploads/{org_id}/{upload_id}",
        content_type=content_type,
        max_bytes=media.MAX_BYTES[kind],
        created_at=now,
        expires_at=now + timedelta(minutes=UPLOAD_MINUTES),
    )
    target = await files.upload_target(
        upload.path, content_type, upload.max_bytes, upload.expires_at
    )
    await store.save_upload(docs, upload)
    return upload, target


async def complete_upload(
    docs: Documents, files: FileStorage, upload: UploadRecord
) -> UploadRecord:
    """Checks the uploaded file by its content. A refused file is deleted."""
    if upload.status is not UploadStatus.WAITING:
        return upload
    size = await files.size(upload.path)
    if size is None:
        raise conflict("not_uploaded", "The file hasn't been uploaded yet.")
    head = await files.read_head(upload.path, media.HEAD_BYTES)
    try:
        info = media.check(upload.kind, head, size)
        if info.content_type != upload.content_type:
            raise media.InvalidFile("The file doesn't match the type you said it was.")
    except media.InvalidFile as exc:
        await files.delete(upload.path)
        rejected = replace(upload, status=UploadStatus.REJECTED, reason=exc.reason)
        await store.save_upload(docs, rejected)
        return rejected
    ready = replace(
        upload, status=UploadStatus.READY, size_bytes=size, width=info.width, height=info.height
    )
    await store.save_upload(docs, ready)
    return ready


async def org_upload(docs: Documents, org_id: str, upload_id: str) -> UploadRecord:
    upload = await store.get_upload(docs, upload_id)
    if upload is None or upload.org_id != org_id:
        raise not_found("No such upload.")
    return upload


async def org_draft(docs: Documents, org_id: str, hotel_id: str) -> DraftRecord:
    draft = await store.get_draft(docs, hotel_id)
    if draft is None or draft.org_id != org_id:
        raise not_found("No such hotel.")
    return draft


def region_ids_for(city: str, all_regions: list[RegionRecord]) -> set[str | None]:
    from app.features.staff.repository import region_of

    return {region_of(city, all_regions)}


__all__ = ["ReviewStatus", "dump"]
