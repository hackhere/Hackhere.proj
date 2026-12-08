"""Admin and manager rules: the review queue, decisions, staff access, regions, offers,
stats, switches and organisations.

Every decision checks the item's version (`409 version_conflict` if it changed while
the reviewer looked at it) and that it is still waiting (`409 already_decided`), in the
same transaction that writes the outcome and its audit entry. Nobody reviews their own
work (`403 self_review`), and managers only review their own regions.
"""

from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import Any

from pydantic import TypeAdapter

from app.core import media
from app.core.clock import INDIA
from app.core.documents import Documents, Tx, dump, load
from app.core.errors import ApiError, invalid_request, not_found
from app.core.roles import Role
from app.features.admin.schemas import Decision, QueueItem, RegionStats
from app.features.hotel_details.catalogue_store import (
    catalogue_changed,
    hotel_path,
    read_hotel,
)
from app.features.notifications.repository import NotificationStore
from app.features.notifications.schemas import NotificationKind
from app.features.room_booking.repository import (
    SWITCHES_PATH,
    BookingRecord,
    BookingState,
)
from app.features.staff.access import covers, forbidden
from app.features.staff.repository import (
    Audit,
    OrgRecord,
    StaffRecord,
    admins,
    get_org,
    new_id,
    org_path,
    put_staff,
    region_of,
    regions,
    staff_in_tx,
)
from app.features.suppliers import repository as store
from app.features.suppliers.repository import (
    UPLOAD_PREFIX,
    ApplicationRecord,
    DraftRecord,
    ReviewStatus,
    application_path,
    draft_path,
)
from app.features.suppliers.service import (
    conflict,
    content_from_hotel,
    go_live,
    publish_files,
    version_conflict,
)
from app.features.tours.repository import (
    TourRecord,
    TourStatus,
    get_tour,
    refresh_tour_flags,
    tour_path,
    tours_in_status,
)
from app.integrations.storage.files import FileStorage

_TIME = TypeAdapter(datetime)


def stored_time(moment: datetime) -> str:
    """A time as the store keeps it, for range queries."""
    return str(_TIME.dump_python(moment, mode="json"))


def already_decided() -> ApiError:
    return conflict("already_decided", "Someone has already decided this.")


def self_review() -> ApiError:
    return ApiError(403, "self_review", "You can't review your own organisation's work.")


def outside_regions() -> ApiError:
    return forbidden("This is outside the regions you look after.")


def check_reviewer(
    reviewer: StaffRecord,
    region_ids: set[str | None],
    *,
    submitter: str | None,
    org_id: str | None,
) -> None:
    if not covers(reviewer, region_ids):
        raise outside_regions()
    if submitter == reviewer.uid or (org_id is not None and reviewer.org_id == org_id):
        raise self_review()


def check_waiting(version: int, waiting: bool, decision: Decision) -> None:
    if version != decision.version:
        raise version_conflict()
    if not waiting:
        raise already_decided()


# The queue


async def queue(docs: Documents, reviewer: StaffRecord, today: date) -> list[QueueItem]:
    """Waiting items in the reviewer's regions, oldest first."""
    all_regions = await regions(docs)
    items: list[QueueItem] = []
    for application in await store.applications_in(docs, ReviewStatus.PENDING):
        if covers(reviewer, set(application.region_ids)):
            items.append(
                QueueItem(
                    kind="application",
                    id=application.id,
                    title=application.business_name,
                    region_id=application.region_ids[0] if application.region_ids else None,
                    submitted_at=application.created_at,
                    version=application.version,
                )
            )
    for draft in await store.drafts_in(docs, ReviewStatus.PENDING):
        region = region_of(draft.content.city, all_regions)
        if covers(reviewer, {region}):
            items.append(
                QueueItem(
                    kind="hotel",
                    id=draft.hotel_id,
                    title=draft.content.name,
                    region_id=region,
                    submitted_at=draft.submitted_at,
                    version=draft.version,
                )
            )
    for tour in await tours_in_status(docs, TourStatus.PENDING):
        hotel = await read_hotel(docs, tour.hotel_id, today)
        region = region_of(hotel.city, all_regions) if hotel else None
        if covers(reviewer, {region}):
            items.append(
                QueueItem(
                    kind="tour",
                    id=tour.id,
                    title=f"{tour.title} ({hotel.name if hotel else tour.hotel_id})",
                    region_id=region,
                    submitted_at=tour.created_at,
                    version=tour.version,
                )
            )
    items.sort(key=lambda i: (i.submitted_at or datetime.min.replace(tzinfo=INDIA), i.id))
    return items


# Applications


async def review_application(
    docs: Documents, reviewer: StaffRecord, application_id: str
) -> ApplicationRecord:
    application = await store.get_application(docs, application_id)
    if application is None or not covers(reviewer, set(application.region_ids)):
        raise not_found("No such application.")
    return application


async def decide_application(
    docs: Documents,
    notifications: NotificationStore,
    reviewer: StaffRecord,
    application_id: str,
    decision: Decision,
    now: datetime,
) -> ApplicationRecord:
    """Approving creates the organisation and makes the applicant its owner."""
    application = await review_application(docs, reviewer, application_id)
    check_reviewer(reviewer, set(application.region_ids), submitter=application.uid, org_id=None)

    async def attempt(tx: Tx) -> ApplicationRecord:
        data = await tx.get(application_path(application_id))
        current = load(ApplicationRecord, data or {})
        check_waiting(current.version, current.status is ReviewStatus.PENDING, decision)
        decided = replace(
            current,
            version=current.version + 1,
            decided_by=reviewer.uid,
            decided_at=now,
            reason=decision.reason,
        )
        if decision.decision == "approve":
            applicant = await staff_in_tx(tx, current.uid)
            if applicant.org_id is not None:
                raise conflict("already_supplier", "The applicant already has a supplier.")
            org = OrgRecord(
                id=new_id("org"),
                name=current.business_name,
                owner_uid=current.uid,
                region_ids=current.region_ids,
                contact_phone=current.contact_phone,
                created_at=now,
                gstin=current.gstin,
            )
            tx.set(org_path(org.id), dump(org))
            put_staff(
                tx,
                replace(
                    applicant,
                    roles=tuple(dict.fromkeys((*applicant.roles, Role.SUPPLIER))),
                    org_id=org.id,
                    org_role="owner",
                ),
            )
            decided = replace(decided, status=ReviewStatus.APPROVED, org_id=org.id)
        else:
            decided = replace(decided, status=ReviewStatus.REJECTED)
        tx.set(application_path(application_id), dump(decided))
        Audit(
            actor_uid=reviewer.uid,
            action=f"application.{decision.decision}",
            target=application_path(application_id),
            at=now,
            reason=decision.reason,
            after={"status": decided.status.value, "org_id": decided.org_id},
        ).write(tx)
        return decided

    decided = await docs.run(attempt)
    if decided.status is ReviewStatus.APPROVED:
        await notifications.add(
            decided.uid,
            NotificationKind.ACCOUNT,
            "Supplier application approved",
            f"{decided.business_name} can now add hotels in the supplier portal.",
        )
    else:
        await notifications.add(
            decided.uid,
            NotificationKind.ACCOUNT,
            "Supplier application not approved",
            decision.reason or "",
        )
    return decided


# Hotels


async def review_hotel(
    docs: Documents, reviewer: StaffRecord, hotel_id: str
) -> tuple[DraftRecord, str | None]:
    draft = await store.get_draft(docs, hotel_id)
    region = region_of(draft.content.city, await regions(docs)) if draft else None
    if draft is None or not covers(reviewer, {region}):
        raise not_found("No such hotel.")
    return draft, region


async def decide_hotel(
    docs: Documents,
    files: FileStorage,
    notifications: NotificationStore,
    reviewer: StaffRecord,
    hotel_id: str,
    decision: Decision,
    now: datetime,
    today: date,
) -> DraftRecord:
    """Approving publishes the draft's photos and makes the draft what guests see."""
    draft, region = await review_hotel(docs, reviewer, hotel_id)
    check_reviewer(reviewer, {region}, submitter=draft.submitted_by, org_id=draft.org_id)
    check_waiting(draft.version, draft.status is ReviewStatus.PENDING, decision)
    approve = decision.decision == "approve"
    content = await publish_files(docs, files, draft) if approve else draft.content
    decided = replace(
        draft,
        content=content,
        status=ReviewStatus.APPROVED if approve else ReviewStatus.REJECTED,
        version=draft.version + 1,
        live=draft.live or approve,
        reviewed_by=reviewer.uid,
        reviewed_at=now,
        reason=decision.reason,
    )

    async def write_decision(tx: Tx) -> None:
        data = await tx.get(draft_path(hotel_id))
        current = load(DraftRecord, data or {})
        check_waiting(current.version, current.status is ReviewStatus.PENDING, decision)
        tx.set(draft_path(hotel_id), dump(decided))
        Audit(
            actor_uid=reviewer.uid,
            action=f"hotel.{decision.decision}",
            target=f"hotels/{hotel_id}",
            at=now,
            reason=decision.reason,
            after={"status": decided.status.value, "version": decided.version},
        ).write(tx)

    if approve:
        org = await get_org(docs, draft.org_id)
        await go_live(docs, write_decision, draft=draft, content=content, org=org, today=today)
    else:
        await docs.run(write_decision)
    if draft.submitted_by:
        title, body = (
            (f"{content.name} is live", "Guests can now find and book it.")
            if approve
            else (f"{content.name} needs changes", decision.reason or "")
        )
        await notifications.add(draft.submitted_by, NotificationKind.ACCOUNT, title, body)
    return decided


# Tours


async def review_tour(
    docs: Documents, reviewer: StaffRecord, tour_id: str, today: date
) -> tuple[TourRecord, str | None, str | None]:
    """The tour, its region and its hotel's name."""
    tour = await get_tour(docs, tour_id)
    hotel = await read_hotel(docs, tour.hotel_id, today) if tour else None
    region = region_of(hotel.city, await regions(docs)) if hotel else None
    if tour is None or tour.sample or not covers(reviewer, {region}):
        raise not_found("No such tour.")
    return tour, region, hotel.name if hotel else None


async def decide_tour(
    docs: Documents,
    files: FileStorage,
    notifications: NotificationStore,
    reviewer: StaffRecord,
    tour_id: str,
    decision: Decision,
    now: datetime,
    today: date,
) -> TourRecord:
    """Approving moves the file to its private place for guests' viewers and the
    poster to its public one."""
    tour, region, _ = await review_tour(docs, reviewer, tour_id, today)
    check_reviewer(reviewer, {region}, submitter=tour.submitted_by, org_id=tour.org_id)
    check_waiting(tour.version, tour.status is TourStatus.PENDING, decision)
    decided = replace(
        tour,
        status=TourStatus.APPROVED if decision.decision == "approve" else TourStatus.REJECTED,
        version=tour.version + 1,
        reviewed_by=reviewer.uid,
        reviewed_at=now,
        reason=decision.reason,
    )
    if decision.decision == "approve":
        file = f"tours/{tour.hotel_id}/{tour.id}.{media.EXTENSIONS[tour.content_type]}"
        await files.copy(tour.file, file)
        poster = tour.poster
        if poster.startswith(UPLOAD_PREFIX):
            upload = await store.get_upload(docs, poster.removeprefix(UPLOAD_PREFIX))
            if upload is None:
                raise conflict("upload_missing", "The poster is missing.")
            target = f"published/tours/{tour.id}.{media.EXTENSIONS[upload.content_type]}"
            await files.copy(upload.path, target)
            poster = files.public_link(target)
        decided = replace(decided, file=file, poster=poster)

    async def attempt(tx: Tx) -> None:
        data = await tx.get(tour_path(tour_id))
        current = load(TourRecord, data or {})
        check_waiting(current.version, current.status is TourStatus.PENDING, decision)
        tx.set(tour_path(tour_id), dump(decided))
        Audit(
            actor_uid=reviewer.uid,
            action=f"tour.{decision.decision}",
            target=tour_path(tour_id),
            at=now,
            reason=decision.reason,
            after={"status": decided.status.value},
        ).write(tx)

    await docs.run(attempt)
    await refresh_tour_flags(docs, tour.hotel_id)
    if tour.submitted_by:
        title, body = (
            (f"Tour approved: {tour.title}", "Guests can now open it from the hotel's page.")
            if decision.decision == "approve"
            else (f"Tour not approved: {tour.title}", decision.reason or "")
        )
        await notifications.add(tour.submitted_by, NotificationKind.ACCOUNT, title, body)
    return decided


# Staff access


async def change_access(
    docs: Documents,
    admin: StaffRecord,
    uid: str,
    roles: list[str],
    region_ids: list[str],
    version: int,
    now: datetime,
) -> StaffRecord:
    """Sets someone's staff roles and regions. A supplier keeps their supplier role.
    The last admin can't lose the role (`409 last_admin`)."""
    known = {r.id for r in await regions(docs)}
    unknown = [r for r in region_ids if r not in known]
    if unknown:
        raise invalid_request(f"Unknown region {unknown[0]}.", field="regionIds")
    if "manager" in roles and not region_ids:
        raise invalid_request("A manager needs at least one region.", field="regionIds")
    current_admins = {a.uid for a in await admins(docs)}
    if "admin" not in roles and current_admins == {uid}:
        raise conflict("last_admin", "Make someone else an admin first.")

    async def attempt(tx: Tx) -> StaffRecord:
        current = await staff_in_tx(tx, uid)
        if current.version != version:
            raise version_conflict()
        kept = tuple(r for r in current.roles if r in (Role.USER, Role.SUPPLIER))
        updated = put_staff(
            tx,
            replace(
                current,
                roles=tuple(dict.fromkeys((*kept, *(Role(r) for r in roles)))),
                region_ids=tuple(dict.fromkeys(region_ids)) if "manager" in roles else (),
            ),
        )
        Audit(
            actor_uid=admin.uid,
            action="staff.access",
            target=f"staff/{uid}",
            at=now,
            before={"roles": list(current.roles), "region_ids": list(current.region_ids)},
            after={"roles": list(updated.roles), "region_ids": list(updated.region_ids)},
        ).write(tx)
        return updated

    return await docs.run(attempt)


async def staff_members(docs: Documents) -> list[StaffRecord]:
    found: dict[str, StaffRecord] = {}
    for role in (Role.ADMIN, Role.MANAGER):
        for doc in await docs.query("staff", where=[("roles", "array_contains", role.value)]):
            found[doc.id] = load(StaffRecord, doc.data)
    return sorted(found.values(), key=lambda s: s.uid)


# Regions


async def save_region(
    docs: Documents,
    admin: StaffRecord,
    region_id: str,
    name: str,
    cities: list[str],
    now: datetime,
) -> None:
    """A city belongs to one region at most (`409 city_in_other_region`)."""
    cities = list(dict.fromkeys(c.strip() for c in cities))
    for other in await regions(docs):
        clash = set(other.cities) & set(cities)
        if other.id != region_id and clash:
            raise conflict(
                "city_in_other_region", f"{sorted(clash)[0]} is already in {other.name}."
            )

    async def attempt(tx: Tx) -> None:
        before = await tx.get(f"regions/{region_id}")
        after = {"name": name, "cities": cities}
        tx.set(f"regions/{region_id}", after)
        Audit(
            actor_uid=admin.uid,
            action="region.save",
            target=f"regions/{region_id}",
            at=now,
            before=before,
            after=after,
        ).write(tx)

    await docs.run(attempt)


async def delete_region(docs: Documents, admin: StaffRecord, region_id: str, now: datetime) -> None:
    """Refused while a manager or organisation uses it (`409 region_in_use`)."""
    for collection in ("staff", "organisations"):
        used = await docs.query(
            collection, where=[("region_ids", "array_contains", region_id)], limit=1
        )
        if used:
            raise conflict("region_in_use", "Managers or suppliers still use this region.")

    async def attempt(tx: Tx) -> None:
        before = await tx.get(f"regions/{region_id}")
        if before is None:
            raise not_found("No such region.")
        tx.delete(f"regions/{region_id}")
        Audit(
            actor_uid=admin.uid,
            action="region.delete",
            target=f"regions/{region_id}",
            at=now,
            before=before,
        ).write(tx)

    await docs.run(attempt)


# Stats


async def stats(
    docs: Documents,
    listed: list[Any],
    reviewer: StaffRecord,
    start: date,
    end: date,
) -> list[RegionStats]:
    """Bookings made from `start` to `end` (India dates, both included), by region."""
    all_regions = await regions(docs)
    names: dict[str | None, str] = {r.id: r.name for r in all_regions}
    names[None] = "Other cities"
    shown = [r for r in names if covers(reviewer, {r})]
    first = datetime.combine(start, time(), INDIA)
    after_last = datetime.combine(end + timedelta(days=1), time(), INDIA)
    found = await docs.query(
        "bookings",
        where=[
            ("created_at", ">=", stored_time(first)),
            ("created_at", "<", stored_time(after_last)),
        ],
    )
    bookings = [load(BookingRecord, d.data) for d in found]
    rows = []
    for region_id in shown:
        mine = [b for b in bookings if region_of(b.hotel_city, all_regions) == region_id]
        paid = [b for b in mine if b.paid_paise > 0]
        rows.append(
            RegionStats(
                region_id=region_id,
                region_name=names[region_id],
                listed_hotels=sum(1 for h in listed if region_of(h.city, all_regions) == region_id),
                paid_bookings=sum(1 for b in paid if b.state is BookingState.CONFIRMED),
                cancelled_bookings=sum(1 for b in paid if b.state is BookingState.CANCELLED),
                room_nights=sum(
                    b.rooms * len(b.nights) for b in paid if b.state is BookingState.CONFIRMED
                ),
                revenue=round(sum(b.paid_paise - b.refunded_paise for b in paid) / 100),
            )
        )
    return rows


# Switches


async def set_switches(
    docs: Documents, admin: StaffRecord, bookings_paused: bool, reason: str, now: datetime
) -> None:
    async def attempt(tx: Tx) -> None:
        before = await tx.get(SWITCHES_PATH)
        after = {**(before or {}), "bookings_paused": bookings_paused}
        tx.set(SWITCHES_PATH, after)
        Audit(
            actor_uid=admin.uid,
            action="switches.change",
            target=SWITCHES_PATH,
            at=now,
            reason=reason,
            before=before,
            after=after,
        ).write(tx)

    await docs.run(attempt)


# Organisations


async def set_suspended(
    docs: Documents,
    admin: StaffRecord,
    org_id: str,
    suspended: bool,
    reason: str,
    now: datetime,
) -> OrgRecord:
    """Suspending hides the organisation's hotels from guests and stops its portal
    changes; bookings already made stand."""
    hotel_ids = [d.hotel_id for d in await store.drafts_of(docs, org_id) if d.live]

    async def attempt(tx: Tx) -> OrgRecord:
        data = await tx.get(org_path(org_id))
        if data is None:
            raise not_found("No such organisation.")
        live = await tx.get_many([hotel_path(h) for h in hotel_ids])
        org = replace(load(OrgRecord, data), suspended=suspended)
        tx.set(org_path(org_id), dump(org))
        for hotel_id, hotel in zip(hotel_ids, live, strict=True):
            if hotel is not None:
                tx.merge(hotel_path(hotel_id), {"suspended": suspended})
        Audit(
            actor_uid=admin.uid,
            action="organisation.suspend" if suspended else "organisation.restore",
            target=org_path(org_id),
            at=now,
            reason=reason,
            after={"suspended": suspended, "hotels": hotel_ids},
        ).write(tx)
        return org

    org = await docs.run(attempt)
    catalogue_changed(docs)
    return org


async def assign_hotel(
    docs: Documents,
    admin: StaffRecord,
    org_id: str,
    hotel_id: str,
    reason: str,
    now: datetime,
    today: date,
) -> None:
    """Hands a live hotel nobody manages yet (such as one loaded before the portal) to
    an organisation, which can then change its rates and send edits for review."""
    org = await get_org(docs, org_id)
    if org is None:
        raise not_found("No such organisation.")
    hotel = await read_hotel(docs, hotel_id, today)
    if hotel is None:
        raise not_found("No such hotel.")
    cities = {c for r in await regions(docs) if r.id in org.region_ids for c in r.cities}
    if hotel.city not in cities:
        raise invalid_request(
            "The hotel's city isn't in the organisation's regions.", field="hotelId"
        )
    draft = DraftRecord(
        hotel_id=hotel_id,
        org_id=org_id,
        content=content_from_hotel(hotel),
        status=ReviewStatus.APPROVED,
        version=1,
        updated_at=now,
        updated_by=admin.uid,
        live=True,
    )

    async def attempt(tx: Tx) -> None:
        if await tx.get(draft_path(hotel_id)) is not None:
            raise conflict("hotel_managed", "An organisation already manages this hotel.")
        tx.set(draft_path(hotel_id), dump(draft))
        tx.merge(hotel_path(hotel_id), {"org_id": org_id, "suspended": org.suspended})
        Audit(
            actor_uid=admin.uid,
            action="hotel.assign",
            target=f"hotels/{hotel_id}",
            at=now,
            reason=reason,
            after={"org_id": org_id},
        ).write(tx)

    await docs.run(attempt)
    catalogue_changed(docs)


async def log_change(
    docs: Documents,
    admin: StaffRecord,
    action: str,
    target: str,
    now: datetime,
    write: Any,
    before: Any = None,
    after: Any = None,
) -> None:
    """Runs `write(tx)` and writes its audit entry in one transaction."""

    async def attempt(tx: Tx) -> None:
        write(tx)
        Audit(
            actor_uid=admin.uid,
            action=action,
            target=target,
            at=now,
            before=before,
            after=after,
        ).write(tx)

    await docs.run(attempt)
