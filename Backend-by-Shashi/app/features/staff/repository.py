"""Who may do what beyond booking: staff roles, regions, supplier organisations, and
the audit log of every decision.

- `staff/{uid}`: roles (`supplier`, `manager`, `admin`), the regions a manager looks
  after, and the supplier organisation a supplier belongs to
- `regions/{id}`: `{name, cities}`: managers review what is in their regions' cities
- `organisations/{id}`: a supplier business, which owns hotels
- `auditLog/{id}`: who decided what, when, why, and what it changed

Roles live here, not in login tokens, so granting or removing one takes effect on the
next request.
"""

import secrets
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Literal

from app.core.documents import Data, Documents, Tx, dump, load
from app.core.roles import Role


@dataclass(frozen=True)
class StaffRecord:
    uid: str
    roles: tuple[Role, ...] = ()
    region_ids: tuple[str, ...] = ()
    org_id: str | None = None
    org_role: Literal["owner", "staff"] | None = None
    version: int = 0

    def has(self, role: Role) -> bool:
        return role in self.roles


@dataclass(frozen=True)
class RegionRecord:
    id: str
    name: str
    cities: tuple[str, ...]


@dataclass(frozen=True)
class OrgRecord:
    id: str
    name: str
    owner_uid: str
    region_ids: tuple[str, ...]
    contact_phone: str
    created_at: datetime
    gstin: str | None = None
    suspended: bool = False


@dataclass(frozen=True)
class AuditEntry:
    id: str
    at: datetime
    actor_uid: str
    action: str
    target: str
    reason: str | None = None
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None


def staff_path(uid: str) -> str:
    return f"staff/{uid}"


def org_path(org_id: str) -> str:
    return f"organisations/{org_id}"


async def get_staff(docs: Documents, uid: str) -> StaffRecord:
    data = await docs.get(staff_path(uid))
    return load(StaffRecord, data) if data else StaffRecord(uid)


async def staff_in_tx(tx: Tx, uid: str) -> StaffRecord:
    data = await tx.get(staff_path(uid))
    return load(StaffRecord, data) if data else StaffRecord(uid)


def put_staff(tx: Tx, staff: StaffRecord) -> StaffRecord:
    saved = replace(staff, version=staff.version + 1)
    tx.set(staff_path(staff.uid), dump(saved))
    return saved


async def admins(docs: Documents) -> list[StaffRecord]:
    found = await docs.query("staff", where=[("roles", "array_contains", Role.ADMIN.value)])
    return [load(StaffRecord, d.data) for d in found]


async def org_members(docs: Documents, org_id: str) -> list[StaffRecord]:
    found = await docs.query("staff", where=[("org_id", "==", org_id)])
    return [load(StaffRecord, d.data) for d in found]


async def regions(docs: Documents) -> list[RegionRecord]:
    found = await docs.query("regions")
    return [
        RegionRecord(id=d.id, name=d.data["name"], cities=tuple(d.data["cities"])) for d in found
    ]


def region_of(city: str, all_regions: list[RegionRecord]) -> str | None:
    return next((r.id for r in all_regions if city in r.cities), None)


async def get_org(docs: Documents, org_id: str) -> OrgRecord | None:
    data = await docs.get(org_path(org_id))
    return load(OrgRecord, data) if data else None


async def all_orgs(docs: Documents) -> list[OrgRecord]:
    return [load(OrgRecord, d.data) for d in await docs.query("organisations")]


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


@dataclass
class Audit:
    """Collects an audit entry for writing inside the decision's own transaction."""

    actor_uid: str
    action: str
    target: str
    at: datetime
    reason: str | None = None
    before: Data | None = None
    after: Data | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def write(self, tx: Tx) -> AuditEntry:
        entry = AuditEntry(
            id=new_id("aud"),
            at=self.at,
            actor_uid=self.actor_uid,
            action=self.action,
            target=self.target,
            reason=self.reason,
            before=self.before,
            after=self.after,
        )
        tx.set(f"auditLog/{entry.id}", dump(entry))
        return entry


async def audit_entries(docs: Documents, limit: int) -> list[AuditEntry]:
    found = await docs.query("auditLog", order_by="at", descending=True, limit=limit)
    return [load(AuditEntry, d.data) for d in found]
