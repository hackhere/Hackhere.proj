"""The supplier portal (v0.5 proposal, section 4): applying, the organisation, hotels,
rates and availability, uploads, tours, and bookings at the supplier's hotels."""

from dataclasses import replace
from datetime import date, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.errors import ApiError, invalid_request, not_found
from app.core.roles import Role
from app.core.security import CurrentUser, get_identity
from app.deps import Catalogue, Files, Now, Store, Today
from app.features.authentication.identity import IdentityProvider
from app.features.hotel_details.repository import PhotoRecord
from app.features.room_booking import repository as booking_store
from app.features.room_booking.repository import BookingState
from app.features.room_booking.service import app_status
from app.features.staff.access import Staff, Supplier
from app.features.staff.repository import (
    get_staff,
    org_members,
    put_staff,
    staff_in_tx,
)
from app.features.suppliers import repository as store
from app.features.suppliers import service
from app.features.suppliers.repository import (
    UPLOAD_PREFIX,
    ApplicationRecord,
    DraftRecord,
    ReviewStatus,
    UploadRecord,
    UploadStatus,
)
from app.features.suppliers.schemas import (
    AddStaffRequest,
    Application,
    ApplicationRequest,
    ApplicationResponse,
    ApplicationsResponse,
    CalendarChange,
    CalendarNight,
    CalendarResponse,
    Draft,
    DraftResponse,
    GuestBooking,
    GuestBookingsResponse,
    Member,
    Organisation,
    OrganisationResponse,
    SaveDraftRequest,
    SupplierHotel,
    SupplierHotelsResponse,
    SupplierTour,
    SupplierTourResponse,
    SupplierToursResponse,
    TourRequest,
    Upload,
    UploadRequest,
    UploadResponse,
    UploadTargetOut,
    VersionRequest,
)
from app.features.tours.repository import (
    TourRecord,
    TourStatus,
    get_tour,
    refresh_tour_flags,
    save_tour,
    tours_for_hotel,
)
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/supplier")
Identity = Annotated[IdentityProvider, Depends(get_identity)]
ERRORS: dict[int | str, dict[str, Any]] = {
    code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409)
}


def to_application(record: ApplicationRecord) -> Application:
    return Application(
        id=record.id,
        status=record.status.value,
        business_name=record.business_name,
        region_ids=list(record.region_ids),
        created_at=record.created_at,
        version=record.version,
        reason=record.reason,
    )


# Applying


@router.post(
    "/applications",
    status_code=status.HTTP_201_CREATED,
    response_model=ApplicationResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Apply to become a supplier",
)
async def apply(
    body: ApplicationRequest, user: CurrentUser, staff: Staff, docs: Store, now: Now
) -> ApplicationResponse:
    """Any logged-in user can apply. A manager for the chosen regions decides."""
    if staff.org_id is not None:
        raise service.conflict("already_supplier", "You already belong to a supplier.")
    earlier = await store.applications_by(docs, user["uid"])
    if any(a.status is ReviewStatus.PENDING for a in earlier):
        raise service.conflict("already_applied", "Your application is being reviewed.")
    known = {d.id for d in await docs.query("regions")}
    unknown = [r for r in body.region_ids if r not in known]
    if unknown:
        raise invalid_request(f"Unknown region {unknown[0]}.", field="regionIds")
    record = ApplicationRecord(
        id=service.new_id("app"),
        uid=user["uid"],
        email=user["email"],
        business_name=body.business_name,
        contact_name=body.contact_name,
        contact_phone=body.contact_phone,
        address=body.address,
        region_ids=tuple(dict.fromkeys(body.region_ids)),
        gstin=body.gstin,
        note=body.note,
        created_at=now,
    )
    await docs.set(store.application_path(record.id), service.dump(record))
    return ApplicationResponse(application=to_application(record))


@router.get("/applications", response_model=ApplicationsResponse, response_model_exclude_none=True)
async def my_applications(user: CurrentUser, docs: Store) -> ApplicationsResponse:
    records = await store.applications_by(docs, user["uid"])
    return ApplicationsResponse(applications=[to_application(r) for r in records])


# The organisation


@router.get("/organisation", response_model=OrganisationResponse, responses=ERRORS)
async def organisation(ctx: Supplier, docs: Store, identity: Identity) -> OrganisationResponse:
    members = []
    for member in await org_members(docs, ctx.org.id):
        account = await identity.get_account(member.uid)
        members.append(
            Member(
                uid=member.uid,
                role=member.org_role or "staff",
                name=account.full_name if account else None,
                email=account.email if account else None,
            )
        )
    return OrganisationResponse(
        organisation=Organisation(
            id=ctx.org.id,
            name=ctx.org.name,
            region_ids=list(ctx.org.region_ids),
            suspended=ctx.org.suspended,
            members=members,
        )
    )


@router.post(
    "/organisation/staff",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERRORS,
    summary="Add a staff member by email",
)
async def add_staff(
    body: AddStaffRequest, ctx: Supplier, docs: Store, identity: Identity
) -> Response:
    ctx.require_owner()
    ctx.require_active()
    account = await identity.find_account(body.email)
    if account is None:
        raise not_found("No account has this email. Ask them to sign up first.")

    async def attempt(tx: Any) -> None:
        member = await staff_in_tx(tx, account.uid)
        if member.org_id not in (None, ctx.org.id):
            raise service.conflict("already_supplier", "They belong to another supplier.")
        if member.org_id == ctx.org.id:
            return
        put_staff(
            tx,
            replace(
                member,
                roles=tuple(dict.fromkeys((*member.roles, Role.SUPPLIER))),
                org_id=ctx.org.id,
                org_role="staff",
            ),
        )

    await docs.run(attempt)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/organisation/staff/{uid}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS
)
async def remove_staff(uid: str, ctx: Supplier, docs: Store) -> Response:
    ctx.require_owner()
    if uid == ctx.uid:
        raise service.conflict("owner_stays", "The owner can't be removed.")
    member = await get_staff(docs, uid)
    if member.org_id != ctx.org.id:
        raise not_found("No such staff member.")

    async def attempt(tx: Any) -> None:
        current = await staff_in_tx(tx, uid)
        put_staff(
            tx,
            replace(
                current,
                roles=tuple(r for r in current.roles if r != Role.SUPPLIER),
                org_id=None,
                org_role=None,
            ),
        )

    await docs.run(attempt)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Hotels


async def to_draft(
    draft: DraftRecord, catalogue: Catalogue, docs: Store, files: Files, now: Now
) -> Draft:
    return Draft(
        hotel_id=draft.hotel_id,
        status=draft.status.value,
        version=draft.version,
        live=draft.live,
        content=await service.content_out(draft.content, catalogue, docs, files, now),
        updated_at=draft.updated_at,
        reason=draft.reason,
    )


@router.get("/hotels", response_model=SupplierHotelsResponse, responses=ERRORS)
async def my_hotels(ctx: Supplier, docs: Store, catalogue: Catalogue) -> SupplierHotelsResponse:
    drafts = sorted(await store.drafts_of(docs, ctx.org.id), key=lambda d: d.content.name)
    return SupplierHotelsResponse(
        hotels=[
            SupplierHotel(
                hotel_id=d.hotel_id,
                name=d.content.name,
                city=d.content.city,
                status=d.status.value,
                live=d.live,
                listed=catalogue.repository.get_hotel(d.hotel_id) is not None,
            )
            for d in drafts
        ]
    )


@router.post(
    "/hotels",
    status_code=status.HTTP_201_CREATED,
    response_model=DraftResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Start a new hotel (as a draft)",
)
async def new_hotel(
    body: SaveDraftRequest,
    ctx: Supplier,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    now: Now,
) -> DraftResponse:
    ctx.require_active()
    content = service.content_from_request(body.content, set())
    await service.check_city(docs, ctx.org, content.city)
    await service.check_uploads(docs, ctx.org.id, content)
    draft = DraftRecord(
        hotel_id=service.new_id("htl"),
        org_id=ctx.org.id,
        content=content,
        status=ReviewStatus.DRAFT,
        version=1,
        updated_at=now,
        updated_by=ctx.uid,
    )
    await store.save_draft(docs, draft)
    return DraftResponse(draft=await to_draft(draft, catalogue, docs, files, now))


@router.get(
    "/hotels/{hotel_id}",
    response_model=DraftResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
)
async def get_hotel_draft(
    hotel_id: str, ctx: Supplier, docs: Store, catalogue: Catalogue, files: Files, now: Now
) -> DraftResponse:
    draft = await service.org_draft(docs, ctx.org.id, hotel_id)
    return DraftResponse(draft=await to_draft(draft, catalogue, docs, files, now))


@router.put(
    "/hotels/{hotel_id}",
    response_model=DraftResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Edit a hotel's draft",
)
async def edit_hotel(
    hotel_id: str,
    body: SaveDraftRequest,
    ctx: Supplier,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    now: Now,
) -> DraftResponse:
    """Changes go live only after review; the live version stays as it is meanwhile."""
    ctx.require_active()
    draft = await service.org_draft(docs, ctx.org.id, hotel_id)
    if body.version != draft.version:
        raise service.version_conflict()
    if draft.status is ReviewStatus.PENDING:
        raise service.conflict("in_review", "This hotel is being reviewed. Wait for the result.")
    content = service.content_from_request(body.content, {r.id for r in draft.content.rooms})
    await service.check_city(docs, ctx.org, content.city)
    await service.check_uploads(docs, ctx.org.id, content)
    draft = replace(
        draft,
        content=content,
        status=ReviewStatus.DRAFT,
        version=draft.version + 1,
        updated_at=now,
        updated_by=ctx.uid,
        reason=None,
    )
    await store.save_draft(docs, draft)
    return DraftResponse(draft=await to_draft(draft, catalogue, docs, files, now))


@router.post(
    "/hotels/{hotel_id}/submit",
    response_model=DraftResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Send a draft for review",
)
async def submit_hotel(
    hotel_id: str,
    body: VersionRequest,
    ctx: Supplier,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    now: Now,
) -> DraftResponse:
    ctx.require_active()
    draft = await service.org_draft(docs, ctx.org.id, hotel_id)
    if body.version != draft.version:
        raise service.version_conflict()
    if draft.status is not ReviewStatus.DRAFT:
        raise service.conflict("nothing_to_submit", "Edit the hotel before sending it again.")
    service.check_complete(draft.content)
    await service.check_city(docs, ctx.org, draft.content.city)
    await service.check_uploads(docs, ctx.org.id, draft.content)
    draft = replace(
        draft,
        status=ReviewStatus.PENDING,
        version=draft.version + 1,
        submitted_by=ctx.uid,
        submitted_at=now,
    )
    await store.save_draft(docs, draft)
    return DraftResponse(draft=await to_draft(draft, catalogue, docs, files, now))


# Rates and availability


async def live_room(docs: Store, ctx: Supplier, hotel_id: str, room_id: str) -> None:
    draft = await service.org_draft(docs, ctx.org.id, hotel_id)
    if not draft.live or await docs.get(f"hotels/{hotel_id}/rooms/{room_id}") is None:
        raise not_found("No such live room. Rates can be set once the hotel is approved.")


def nights_between(start: date, end: date, today: date) -> list[date]:
    if end <= start:
        raise invalid_request("`to` must be after `from`.", field="to")
    if start < today:
        raise invalid_request("Past nights can't be changed.", field="from")
    count = (end - start).days
    if count > service.MAX_CALENDAR_NIGHTS:
        raise invalid_request(
            f"At most {service.MAX_CALENDAR_NIGHTS} nights at a time.", field="to"
        )
    return [start + timedelta(days=i) for i in range(count)]


@router.get(
    "/hotels/{hotel_id}/rooms/{room_id}/calendar",
    response_model=CalendarResponse,
    responses=ERRORS,
    summary="Rates and rooms by night",
)
async def get_calendar(
    hotel_id: str,
    room_id: str,
    ctx: Supplier,
    docs: Store,
    start: Annotated[date, Query(alias="from")],
    end: Annotated[date, Query(alias="to")],
) -> CalendarResponse:
    if end <= start or (end - start).days > service.MAX_CALENDAR_NIGHTS:
        raise invalid_request(f"Ask for 1 to {service.MAX_CALENDAR_NIGHTS} nights.", field="to")
    await live_room(docs, ctx, hotel_id, room_id)
    nights = await service.calendar(docs, hotel_id, room_id, start, end)
    return CalendarResponse(nights=[CalendarNight(**n) for n in nights])


@router.put(
    "/hotels/{hotel_id}/rooms/{room_id}/calendar",
    response_model=CalendarResponse,
    responses=ERRORS,
    summary="Change rates, rooms for sale or closed nights",
)
async def change_calendar(
    hotel_id: str,
    room_id: str,
    body: CalendarChange,
    ctx: Supplier,
    docs: Store,
    today: Today,
) -> CalendarResponse:
    """Takes effect at once (no review). Rooms for sale can't go below rooms already
    booked: `409 below_booked`."""
    ctx.require_active()
    await live_room(docs, ctx, hotel_id, room_id)
    days = nights_between(body.from_, body.to, today)
    await service.change_calendar(
        docs,
        hotel_id,
        room_id,
        days,
        price_paise=body.price * 100 if body.price is not None else None,
        reset_price=body.reset_price,
        rooms=body.rooms,
        reset_rooms=body.reset_rooms,
        closed=body.closed,
    )
    nights = await service.calendar(docs, hotel_id, room_id, days[0], body.to)
    return CalendarResponse(nights=[CalendarNight(**n) for n in nights])


# Uploads


def to_upload(upload: UploadRecord) -> Upload:
    return Upload(
        id=upload.id,
        kind=upload.kind,
        status=upload.status.value,
        size_bytes=upload.size_bytes,
        width=upload.width,
        height=upload.height,
        reason=upload.reason,
    )


@router.post(
    "/uploads",
    status_code=status.HTTP_201_CREATED,
    response_model=UploadResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Get a link to upload a file",
)
async def start_upload(
    body: UploadRequest,
    ctx: Supplier,
    docs: Store,
    files: Files,
    catalogue: Catalogue,
    now: Now,
) -> UploadResponse:
    """Upload the file to `target.url` with `target.method` and `target.headers`, then
    call `/complete` so it's checked."""
    ctx.require_active()
    upload, target = await service.create_upload(
        docs,
        files,
        org_id=ctx.org.id,
        uid=ctx.uid,
        kind=body.kind,
        content_type=body.content_type,
        size_bytes=body.size_bytes,
        now=now,
    )
    return UploadResponse(
        upload=to_upload(upload),
        target=UploadTargetOut(
            url=catalogue.image_url(PhotoRecord(target.url)),
            method=target.method,
            headers=target.headers,
            expires_at=upload.expires_at,
        ),
    )


@router.post(
    "/uploads/{upload_id}/complete",
    response_model=UploadResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Check an uploaded file",
)
async def finish_upload(upload_id: str, ctx: Supplier, docs: Store, files: Files) -> UploadResponse:
    """The file is checked by its content: type, size and shape. A refused file is
    deleted and answers `400 invalid_file` with the reason."""
    upload = await service.org_upload(docs, ctx.org.id, upload_id)
    upload = await service.complete_upload(docs, files, upload)
    if upload.status is UploadStatus.REJECTED:
        raise ApiError(400, "invalid_file", upload.reason or "This file can't be used.")
    return UploadResponse(upload=to_upload(upload))


@router.get("/uploads/{upload_id}", response_model=UploadResponse, response_model_exclude_none=True)
async def get_upload(upload_id: str, ctx: Supplier, docs: Store) -> UploadResponse:
    return UploadResponse(upload=to_upload(await service.org_upload(docs, ctx.org.id, upload_id)))


# Tours


def to_supplier_tour(tour: TourRecord) -> SupplierTour:
    return SupplierTour(
        id=tour.id,
        kind=tour.kind,
        title=tour.title,
        room_id=tour.room_id,
        status=tour.status.value,
        reason=tour.reason,
    )


@router.get(
    "/hotels/{hotel_id}/tours",
    response_model=SupplierToursResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
)
async def hotel_tours(hotel_id: str, ctx: Supplier, docs: Store) -> SupplierToursResponse:
    await service.org_draft(docs, ctx.org.id, hotel_id)
    tours = await tours_for_hotel(docs, hotel_id)
    return SupplierToursResponse(tours=[to_supplier_tour(t) for t in tours])


@router.post(
    "/hotels/{hotel_id}/tours",
    status_code=status.HTTP_201_CREATED,
    response_model=SupplierTourResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Send a 360° photo or 3D model for review",
)
async def submit_tour(
    hotel_id: str, body: TourRequest, ctx: Supplier, docs: Store, now: Now
) -> SupplierTourResponse:
    ctx.require_active()
    draft = await service.org_draft(docs, ctx.org.id, hotel_id)
    if not draft.live:
        raise service.conflict("not_live", "Tours can be added once the hotel is approved.")
    if body.room_id is not None and body.room_id not in {r.id for r in draft.content.rooms}:
        raise invalid_request("Unknown room.", field="roomId")
    upload = await service.org_upload(docs, ctx.org.id, body.upload_id)
    poster = await service.org_upload(docs, ctx.org.id, body.poster_upload_id)
    if upload.status is not UploadStatus.READY or upload.kind != body.kind:
        raise invalid_request(f"The upload isn't a checked {body.kind}.", field="uploadId")
    if poster.status is not UploadStatus.READY or poster.kind != "photo":
        raise invalid_request("The poster isn't a checked photo.", field="posterUploadId")
    tour = TourRecord(
        id=service.new_id("tour"),
        hotel_id=hotel_id,
        kind=body.kind,
        title=body.title,
        file=upload.path,
        content_type=upload.content_type,
        size_bytes=upload.size_bytes or 0,
        poster=UPLOAD_PREFIX + poster.id,
        status=TourStatus.PENDING,
        created_at=now,
        room_id=body.room_id,
        org_id=ctx.org.id,
        initial_heading=body.initial_heading,
        submitted_by=ctx.uid,
    )
    await save_tour(docs, tour)
    return SupplierTourResponse(tour=to_supplier_tour(tour))


@router.delete("/tours/{tour_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
async def withdraw_tour(tour_id: str, ctx: Supplier, docs: Store) -> Response:
    """Withdraws a tour waiting for review, or takes an approved one down."""
    tour = await get_tour(docs, tour_id)
    if tour is None or tour.org_id != ctx.org.id:
        raise not_found("No such tour.")
    if tour.status in (TourStatus.PENDING, TourStatus.APPROVED):
        await save_tour(docs, replace(tour, status=TourStatus.WITHDRAWN, version=tour.version + 1))
        await refresh_tour_flags(docs, tour.hotel_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Bookings at the supplier's hotels


@router.get(
    "/bookings",
    response_model=GuestBookingsResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Bookings at my hotels",
)
async def guest_bookings(
    ctx: Supplier,
    docs: Store,
    today: Today,
    hotel_id: Annotated[str | None, Query(alias="hotelId")] = None,
) -> GuestBookingsResponse:
    """Paid and cancelled bookings, by check-in. No payment details."""
    hotels = [d.hotel_id for d in await store.drafts_of(docs, ctx.org.id)]
    if hotel_id is not None:
        if hotel_id not in hotels:
            raise not_found("No such hotel.")
        hotels = [hotel_id]
    found = await booking_store.bookings_for_hotels(docs, hotels) if hotels else []
    shown = [b for b in found if b.state in (BookingState.CONFIRMED, BookingState.CANCELLED)]
    shown.sort(key=lambda b: (b.check_in, b.reference))
    return GuestBookingsResponse(
        bookings=[
            GuestBooking(
                reference=b.reference,
                hotel_id=b.hotel_id,
                hotel_name=b.hotel_name,
                room_name=b.room_name,
                guest_name=b.guest_name,
                check_in=b.check_in,
                check_out=b.check_out,
                rooms=b.rooms,
                guests=b.guests,
                status=app_status(b, today).value,
            )
            for b in shown
        ]
    )
