"""Access checks for the supplier and admin endpoints.

Each request reads the caller's staff record, so a role granted or removed counts at
once. Errors: `403 forbidden` when logged in without the role.
"""

from dataclasses import dataclass, replace
from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.core.errors import ApiError
from app.core.roles import Role
from app.core.security import CurrentUser
from app.deps import Store
from app.features.staff.repository import OrgRecord, StaffRecord, get_org, get_staff


def forbidden(message: str = "Your account isn't allowed to do this.") -> ApiError:
    return ApiError(403, "forbidden", message)


async def get_staff_member(user: CurrentUser, docs: Store) -> StaffRecord:
    staff = await get_staff(docs, user["uid"])
    email = (user["email"] or "").lower()
    if email and email in {e.lower() for e in settings.dev_admin_emails}:
        staff = replace(staff, roles=tuple({*staff.roles, Role.ADMIN}))
    return staff


Staff = Annotated[StaffRecord, Depends(get_staff_member)]


@dataclass(frozen=True)
class SupplierContext:
    staff: StaffRecord
    org: OrgRecord

    @property
    def uid(self) -> str:
        return self.staff.uid

    def require_active(self) -> None:
        if self.org.suspended:
            raise ApiError(
                403, "organisation_suspended", "Your organisation is suspended. Contact support."
            )

    def require_owner(self) -> None:
        if self.staff.org_role != "owner":
            raise forbidden("Only the organisation's owner can do this.")


async def get_supplier(staff: Staff, docs: Store) -> SupplierContext:
    if not staff.has(Role.SUPPLIER) or staff.org_id is None:
        raise forbidden("This is for approved suppliers. Apply at /supplier/applications.")
    org = await get_org(docs, staff.org_id)
    if org is None:
        raise forbidden()
    return SupplierContext(staff, org)


Supplier = Annotated[SupplierContext, Depends(get_supplier)]


async def get_reviewer(staff: Staff) -> StaffRecord:
    if not (staff.has(Role.MANAGER) or staff.has(Role.ADMIN)):
        raise forbidden()
    return staff


async def get_admin(staff: Staff) -> StaffRecord:
    if not staff.has(Role.ADMIN):
        raise forbidden()
    return staff


Reviewer = Annotated[StaffRecord, Depends(get_reviewer)]
Admin = Annotated[StaffRecord, Depends(get_admin)]


def covers(reviewer: StaffRecord, region_ids: set[str | None]) -> bool:
    """Whether a reviewer looks after all these regions (admins look after all)."""
    if reviewer.has(Role.ADMIN):
        return True
    return bool(region_ids) and None not in region_ids and region_ids <= set(reviewer.region_ids)
