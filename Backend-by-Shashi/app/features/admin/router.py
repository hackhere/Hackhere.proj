"""The admin and manager portal (v0.5 proposal, section 5).

Managers (and admins) review what suppliers send: applications, hotels and tours, in
their own regions. Admins also manage staff access, regions, offers, the bookings
switch and supplier organisations. Every change is written to the audit log.
"""

from datetime import date, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.documents import dump
from app.core.errors import invalid_request, not_found
from app.core.security import get_identity
from app.deps import Catalogue, Files, Notifications, Now, Store, Today
from app.features.admin import service
from app.features.admin.schemas import (
    AccessChange,
    AdminOffer,
    AdminOfferResponse,
    AdminOffersResponse,
    AdminOrganisation,
    AdminOrganisationResponse,
    AdminOrganisationsResponse,
    ApplicationDetails,
    ApplicationDetailsResponse,
    AssignHotel,
    AuditItem,
    AuditResponse,
    Decision,
    HotelReview,
    HotelReviewResponse,
    QueueResponse,
    Region,
    RegionChange,
    RegionsResponse,
    StaffAccess,
    StaffAccessResponse,
    StaffListResponse,
    StatsResponse,
    SuspendChange,
    Switches,
    SwitchesChange,
    TourReview,
    TourReviewResponse,
)
from app.features.authentication.identity import IdentityProvider
from app.features.hotel_details.catalogue_store import read_hotel
from app.features.hotel_details.repository import PhotoRecord
from app.features.offers.repository import OfferRecord, all_offers, get_offer, offer_path
from app.features.room_booking.repository import bookings_paused
from app.features.staff.access import Admin, Reviewer
from app.features.staff.repository import (
    OrgRecord,
    StaffRecord,
    all_orgs,
    audit_entries,
    get_org,
    get_staff,
    regions,
)
from app.features.suppliers import repository as supplier_store
from app.features.suppliers.repository import ApplicationRecord
from app.features.suppliers.router import to_draft
from app.features.suppliers.service import content_from_hotel, content_out
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/admin")
Identity = Annotated[IdentityProvider, Depends(get_identity)]
ERRORS: dict[int | str, dict[str, Any]] = {
    code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409)
}
REGION_ID = r"^[a-z0-9-]{2,40}$"


# Review


@router.get("/queue", response_model=QueueResponse, responses=ERRORS, summary="Waiting for review")
async def review_queue(reviewer: Reviewer, docs: Store, today: Today) -> QueueResponse:
    """Applications, hotels and tours waiting in the caller's regions, oldest first."""
    return QueueResponse(items=await service.queue(docs, reviewer, today))


def to_application_details(record: ApplicationRecord) -> ApplicationDetails:
    return ApplicationDetails(
        id=record.id,
        status=record.status.value,
        version=record.version,
        uid=record.uid,
        email=record.email,
        business_name=record.business_name,
        contact_name=record.contact_name,
        contact_phone=record.contact_phone,
        address=record.address,
        region_ids=list(record.region_ids),
        gstin=record.gstin,
        note=record.note,
        created_at=record.created_at,
        reason=record.reason,
        org_id=record.org_id,
    )


@router.get(
    "/applications/{application_id}",
    response_model=ApplicationDetailsResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
)
async def get_application(
    application_id: str, reviewer: Reviewer, docs: Store
) -> ApplicationDetailsResponse:
    record = await service.review_application(docs, reviewer, application_id)
    return ApplicationDetailsResponse(application=to_application_details(record))


@router.post(
    "/applications/{application_id}/decision",
    response_model=ApplicationDetailsResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Approve or reject a supplier application",
)
async def decide_application(
    application_id: str,
    body: Decision,
    reviewer: Reviewer,
    docs: Store,
    notifications: Notifications,
    now: Now,
) -> ApplicationDetailsResponse:
    record = await service.decide_application(
        docs, notifications, reviewer, application_id, body, now
    )
    return ApplicationDetailsResponse(application=to_application_details(record))


async def hotel_review(
    hotel_id: str,
    reviewer: StaffRecord,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    now: Now,
    today: date,
) -> HotelReviewResponse:
    draft, region = await service.review_hotel(docs, reviewer, hotel_id)
    org = await get_org(docs, draft.org_id)
    live = await read_hotel(docs, hotel_id, today) if draft.live else None
    return HotelReviewResponse(
        review=HotelReview(
            draft=await to_draft(draft, catalogue, docs, files, now),
            org_name=org.name if org else None,
            region_id=region,
            live=(
                await content_out(content_from_hotel(live), catalogue, docs, files, now)
                if live
                else None
            ),
        )
    )


@router.get(
    "/hotels/{hotel_id}",
    response_model=HotelReviewResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="A hotel's draft, with what guests see now",
)
async def get_hotel_review(
    hotel_id: str,
    reviewer: Reviewer,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    now: Now,
    today: Today,
) -> HotelReviewResponse:
    return await hotel_review(hotel_id, reviewer, docs, catalogue, files, now, today)


@router.post(
    "/hotels/{hotel_id}/decision",
    response_model=HotelReviewResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Approve or reject a hotel's changes",
)
async def decide_hotel(
    hotel_id: str,
    body: Decision,
    reviewer: Reviewer,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    notifications: Notifications,
    now: Now,
    today: Today,
) -> HotelReviewResponse:
    """Approving publishes the hotel (or its changes) at once. Refused with `409
    rooms_in_use` / `below_booked` if the changes would drop rooms guests have booked."""
    await service.decide_hotel(docs, files, notifications, reviewer, hotel_id, body, now, today)
    return await hotel_review(hotel_id, reviewer, docs, catalogue, files, now, today)


async def tour_review(
    tour_id: str,
    reviewer: StaffRecord,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    now: Now,
    today: date,
) -> TourReviewResponse:
    tour, _, hotel_name = await service.review_tour(docs, reviewer, tour_id, today)
    link = await files.private_link(tour.file, now + timedelta(minutes=15))
    poster = tour.poster
    if poster.startswith(supplier_store.UPLOAD_PREFIX):
        upload = await supplier_store.get_upload(
            docs, poster.removeprefix(supplier_store.UPLOAD_PREFIX)
        )
        poster = (
            await files.private_link(upload.path, now + timedelta(minutes=15)) if upload else ""
        )
    return TourReviewResponse(
        tour=TourReview(
            id=tour.id,
            hotel_id=tour.hotel_id,
            hotel_name=hotel_name,
            room_id=tour.room_id,
            kind=tour.kind,
            title=tour.title,
            status=tour.status.value,
            version=tour.version,
            file_url=catalogue.image_url(PhotoRecord(link)),
            poster_url=catalogue.image_url(PhotoRecord(poster)),
            content_type=tour.content_type,
            size_bytes=tour.size_bytes,
            reason=tour.reason,
        )
    )


@router.get(
    "/tours/{tour_id}",
    response_model=TourReviewResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="A tour to review, with a 15-minute link to its file",
)
async def get_tour_review(
    tour_id: str,
    reviewer: Reviewer,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    now: Now,
    today: Today,
) -> TourReviewResponse:
    return await tour_review(tour_id, reviewer, docs, catalogue, files, now, today)


@router.post(
    "/tours/{tour_id}/decision",
    response_model=TourReviewResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Approve or reject a tour",
)
async def decide_tour(
    tour_id: str,
    body: Decision,
    reviewer: Reviewer,
    docs: Store,
    catalogue: Catalogue,
    files: Files,
    notifications: Notifications,
    now: Now,
    today: Today,
) -> TourReviewResponse:
    await service.decide_tour(docs, files, notifications, reviewer, tour_id, body, now, today)
    return await tour_review(tour_id, reviewer, docs, catalogue, files, now, today)


# Stats


@router.get("/stats", response_model=StatsResponse, responses=ERRORS, summary="Bookings by region")
async def region_stats(
    reviewer: Reviewer,
    docs: Store,
    catalogue: Catalogue,
    today: Today,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
) -> StatsResponse:
    """Bookings made in the period (India dates, both included; the last 30 days by
    default). Managers see their own regions only."""
    end = end or today
    start = start or end - timedelta(days=29)
    if start > end or (end - start).days > 366:
        raise invalid_request("Ask for 1 to 367 days.", field="from")
    rows = await service.stats(docs, list(catalogue.repository.list_hotels()), reviewer, start, end)
    return StatsResponse(start=start, to=end, regions=rows)


# Staff access (admins)


async def to_access(member: StaffRecord, identity: IdentityProvider) -> StaffAccess:
    account = await identity.get_account(member.uid)
    return StaffAccess(
        uid=member.uid,
        email=account.email if account else None,
        name=account.full_name if account else None,
        roles=[r.value for r in member.roles],
        region_ids=list(member.region_ids),
        org_id=member.org_id,
        version=member.version,
    )


@router.get(
    "/users",
    response_model=StaffAccessResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Find a user by email",
)
async def find_user(
    admin: Admin,
    docs: Store,
    identity: Identity,
    email: Annotated[str, Query(min_length=3, max_length=320)],
) -> StaffAccessResponse:
    account = await identity.find_account(email)
    if account is None:
        raise not_found("No account has this email.")
    return StaffAccessResponse(user=await to_access(await get_staff(docs, account.uid), identity))


@router.get(
    "/staff",
    response_model=StaffListResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Managers and admins",
)
async def list_staff(admin: Admin, docs: Store, identity: Identity) -> StaffListResponse:
    return StaffListResponse(
        users=[await to_access(m, identity) for m in await service.staff_members(docs)]
    )


@router.put(
    "/users/{uid}/access",
    response_model=StaffAccessResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Set someone's staff roles and regions",
)
async def change_access(
    uid: str, body: AccessChange, admin: Admin, docs: Store, identity: Identity, now: Now
) -> StaffAccessResponse:
    """Takes effect on their next request. `409 last_admin` if it would leave no admin."""
    if await identity.get_account(uid) is None:
        raise not_found("No such user.")
    updated = await service.change_access(
        docs, admin, uid, list(body.roles), body.region_ids, body.version, now
    )
    return StaffAccessResponse(user=await to_access(updated, identity))


# Regions (admins)


@router.get("/regions", response_model=RegionsResponse, responses=ERRORS)
async def list_regions(reviewer: Reviewer, docs: Store) -> RegionsResponse:
    found = sorted(await regions(docs), key=lambda r: r.name)
    return RegionsResponse(
        regions=[Region(id=r.id, name=r.name, cities=list(r.cities)) for r in found]
    )


@router.put(
    "/regions/{region_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERRORS,
    summary="Create or change a region",
)
async def save_region(
    region_id: Annotated[str, Path(pattern=REGION_ID)],
    body: RegionChange,
    admin: Admin,
    docs: Store,
    now: Now,
) -> Response:
    """The ID is 2 to 40 lowercase letters, digits and dashes."""
    await service.save_region(docs, admin, region_id, body.name, body.cities, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/regions/{region_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
async def delete_region(region_id: str, admin: Admin, docs: Store, now: Now) -> Response:
    await service.delete_region(docs, admin, region_id, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Offers (admins)


def to_admin_offer(offer: OfferRecord) -> AdminOffer:
    def rupees(paise: int | None) -> int | None:
        return None if paise is None else paise // 100

    return AdminOffer(
        code=offer.code,
        title=offer.title,
        benefit=offer.benefit,
        terms=offer.terms,
        image=offer.image,
        starts_on=offer.starts_on,
        ends_on=offer.ends_on,
        percent_off=offer.percent_off,
        amount_off=rupees(offer.amount_off_paise),
        max_discount=rupees(offer.max_discount_paise),
        min_spend=offer.min_spend_paise // 100,
        cities=list(offer.cities),
        hotel_ids=list(offer.hotel_ids),
        per_user_limit=offer.per_user_limit,
        total_limit=offer.total_limit,
        active=offer.active,
        funded_by=offer.funded_by,
        used=offer.used,
    )


@router.get(
    "/offers",
    response_model=AdminOffersResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
)
async def list_offers(admin: Admin, docs: Store) -> AdminOffersResponse:
    found = sorted(await all_offers(docs), key=lambda o: o.code)
    return AdminOffersResponse(offers=[to_admin_offer(o) for o in found])


@router.put(
    "/offers/{code}",
    response_model=AdminOfferResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Create or change an offer",
)
async def save_offer(
    code: str, body: AdminOffer, admin: Admin, docs: Store, now: Now
) -> AdminOfferResponse:
    """Changing an offer doesn't change bookings already made with it. `used` is
    ignored: the count is kept."""
    if body.code != code:
        raise invalid_request("The code must match the address.", field="code")

    def paise(rupees: int | None) -> int | None:
        return None if rupees is None else rupees * 100

    record = OfferRecord(
        code=code,
        title=body.title,
        benefit=body.benefit,
        terms=body.terms,
        image=body.image,
        starts_on=body.starts_on,
        ends_on=body.ends_on,
        percent_off=body.percent_off,
        amount_off_paise=paise(body.amount_off),
        max_discount_paise=paise(body.max_discount),
        min_spend_paise=body.min_spend * 100,
        cities=tuple(body.cities),
        hotel_ids=tuple(body.hotel_ids),
        per_user_limit=body.per_user_limit,
        total_limit=body.total_limit,
        active=body.active,
        funded_by=body.funded_by,
    )
    data = dump(record)
    data.pop("used")
    await service.log_change(
        docs,
        admin,
        "offer.save",
        offer_path(code),
        now,
        write=lambda tx: tx.merge(offer_path(code), data),
        after=data,
    )
    saved = await get_offer(docs, code)
    assert saved is not None
    return AdminOfferResponse(offer=to_admin_offer(saved))


# Switches (admins)


@router.get("/switches", response_model=Switches, responses=ERRORS)
async def get_switches(admin: Admin, docs: Store) -> Switches:
    return Switches(bookings_paused=await bookings_paused(docs))


@router.put(
    "/switches",
    response_model=Switches,
    responses=ERRORS,
    summary="Pause or resume new bookings",
)
async def change_switches(body: SwitchesChange, admin: Admin, docs: Store, now: Now) -> Switches:
    """While paused, quotes and new bookings answer `503 bookings_paused`; payments for
    bookings already made still go through."""
    await service.set_switches(docs, admin, body.bookings_paused, body.reason, now)
    return Switches(bookings_paused=await bookings_paused(docs))


# Organisations (admins)


async def to_admin_org(org: OrgRecord, docs: Store) -> AdminOrganisation:
    drafts = await supplier_store.drafts_of(docs, org.id)
    return AdminOrganisation(
        id=org.id,
        name=org.name,
        owner_uid=org.owner_uid,
        region_ids=list(org.region_ids),
        contact_phone=org.contact_phone,
        gstin=org.gstin,
        suspended=org.suspended,
        hotel_ids=sorted(d.hotel_id for d in drafts),
        created_at=org.created_at,
    )


@router.get(
    "/organisations",
    response_model=AdminOrganisationsResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
)
async def list_organisations(admin: Admin, docs: Store) -> AdminOrganisationsResponse:
    orgs = sorted(await all_orgs(docs), key=lambda o: o.name)
    return AdminOrganisationsResponse(organisations=[await to_admin_org(o, docs) for o in orgs])


@router.put(
    "/organisations/{org_id}/suspension",
    response_model=AdminOrganisationResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Suspend or restore a supplier",
)
async def suspend_organisation(
    org_id: str, body: SuspendChange, admin: Admin, docs: Store, now: Now
) -> AdminOrganisationResponse:
    """Suspending hides its hotels from guests and stops portal changes. Bookings already
    made stand."""
    org = await service.set_suspended(docs, admin, org_id, body.suspended, body.reason, now)
    return AdminOrganisationResponse(organisation=await to_admin_org(org, docs))


@router.post(
    "/organisations/{org_id}/hotels",
    response_model=AdminOrganisationResponse,
    response_model_exclude_none=True,
    responses=ERRORS,
    summary="Hand a live hotel to a supplier",
)
async def assign_hotel(
    org_id: str, body: AssignHotel, admin: Admin, docs: Store, now: Now, today: Today
) -> AdminOrganisationResponse:
    """For hotels listed before the supplier joined. `409 hotel_managed` if another
    organisation already has it."""
    await service.assign_hotel(docs, admin, org_id, body.hotel_id, body.reason, now, today)
    org = await get_org(docs, org_id)
    assert org is not None
    return AdminOrganisationResponse(organisation=await to_admin_org(org, docs))


# Audit (admins)


@router.get(
    "/audit", response_model=AuditResponse, response_model_exclude_none=True, responses=ERRORS
)
async def audit_log(
    admin: Admin, docs: Store, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> AuditResponse:
    """The newest entries first."""
    entries = await audit_entries(docs, limit)
    return AuditResponse(
        entries=[
            AuditItem(
                id=e.id,
                at=e.at,
                actor_uid=e.actor_uid,
                action=e.action,
                target=e.target,
                reason=e.reason,
                before=e.before,
                after=e.after,
            )
            for e in entries
        ]
    )
