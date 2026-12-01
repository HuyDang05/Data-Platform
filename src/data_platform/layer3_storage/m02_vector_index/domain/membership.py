"""MATERIALIZED/CURRENT/HISTORICAL/REVOKED membership and the monotonic current head (BR03).

Only an L3-M04 command carrying a COMPLETED receipt, the expected prior head and the expected
projection version may change current visibility; partial M02 writes never do.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from .errors import HeadRegression, TenantMismatch, VisibilityConflict


class MembershipState(StrEnum):
    MATERIALIZED = "MATERIALIZED"
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    REVOKED = "REVOKED"


_ALLOWED = {
    MembershipState.MATERIALIZED: {MembershipState.CURRENT, MembershipState.REVOKED},
    MembershipState.CURRENT: {MembershipState.HISTORICAL, MembershipState.REVOKED},
    MembershipState.HISTORICAL: {MembershipState.CURRENT, MembershipState.REVOKED},
    MembershipState.REVOKED: set(),
}


def transition(state: MembershipState, target: MembershipState) -> MembershipState:
    if target != state and target not in _ALLOWED[state]:
        raise VisibilityConflict("forbidden membership transition")
    return target


@dataclass(frozen=True, slots=True)
class ManifestBinding:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    registered_at: datetime
    correlation_id: str


@dataclass(frozen=True, slots=True)
class VectorMembership:
    organization_id: str
    manifest_id: str
    manifest_version: int
    item_kind: str
    item_id: str
    item_version: int
    artifact_id: str
    artifact_version: int
    state: MembershipState = MembershipState.MATERIALIZED
    valid_from: datetime | None = None
    tombstoned_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class CurrentScopeProjection:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    projection_version: int
    activated_at: datetime
    correlation_id: str
    revoked_at: datetime | None = None


def activate_head(
    current: CurrentScopeProjection | None,
    manifest: ManifestBinding,
    memberships: tuple[VectorMembership, ...],
    *,
    receipt_id: str,
    receipt_checksum: str,
    expected_previous_manifest_version: int | None,
    expected_projection_version: int,
    correlation_id: str,
    now: datetime,
) -> tuple[CurrentScopeProjection, tuple[VectorMembership, ...]]:
    actual_version = current.projection_version if current else 0
    actual_previous = current.manifest_version if current and current.revoked_at is None else None
    if actual_version != expected_projection_version:
        raise VisibilityConflict()
    if expected_previous_manifest_version != actual_previous:
        raise VisibilityConflict("expected prior head is stale")
    if (
        current is not None
        and current.revoked_at is None
        and manifest.manifest_version < current.manifest_version
    ):
        raise HeadRegression()
    if any(item.organization_id != manifest.organization_id for item in memberships):
        raise TenantMismatch()
    target = (manifest.manifest_id, manifest.manifest_version)
    changed: list[VectorMembership] = []
    for item in memberships:
        if (item.manifest_id, item.manifest_version) == target:
            if item.state is MembershipState.REVOKED:
                changed.append(item)
                continue
            state = transition(item.state, MembershipState.CURRENT)
            changed.append(replace(item, state=state, valid_from=now))
        elif item.state is MembershipState.CURRENT:
            changed.append(replace(item, state=transition(item.state, MembershipState.HISTORICAL)))
        else:
            changed.append(item)
    projection = CurrentScopeProjection(
        manifest.organization_id,
        manifest.scope_key,
        manifest.manifest_id,
        manifest.manifest_version,
        manifest.manifest_checksum,
        receipt_id,
        receipt_checksum,
        actual_version + 1,
        now,
        correlation_id,
    )
    return projection, tuple(changed)


def revoke_head(
    current: CurrentScopeProjection,
    memberships: tuple[VectorMembership, ...],
    *,
    expected_projection_version: int,
    now: datetime,
) -> tuple[CurrentScopeProjection, tuple[VectorMembership, ...]]:
    if current.projection_version != expected_projection_version or current.revoked_at is not None:
        raise VisibilityConflict()
    target = (current.manifest_id, current.manifest_version)
    changed = tuple(
        replace(
            item,
            state=transition(item.state, MembershipState.REVOKED),
            tombstoned_at=now,
        )
        if (item.manifest_id, item.manifest_version) == target
        and item.state in {MembershipState.CURRENT, MembershipState.MATERIALIZED}
        else item
        for item in memberships
    )
    return replace(
        current, projection_version=current.projection_version + 1, revoked_at=now
    ), changed


__all__ = [
    "CurrentScopeProjection",
    "ManifestBinding",
    "MembershipState",
    "VectorMembership",
    "activate_head",
    "revoke_head",
    "transition",
]
