"""Manifest membership and monotonic current projection transitions."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum

from .errors import HeadRegression, VisibilityConflict


class MembershipState(StrEnum):
    MATERIALIZED = "MATERIALIZED"
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    REVOKED = "REVOKED"


@dataclass(frozen=True, slots=True)
class ManifestBinding:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    lifecycle: str
    completeness: str
    route_reference: str
    registered_at: datetime
    correlation_id: str

    def __post_init__(self) -> None:
        if self.manifest_version < 1:
            raise ValueError("manifest version must be positive")
        if self.lifecycle not in {"PUBLISHED", "SUPERSEDED", "REVOKED"}:
            raise ValueError("manifest lifecycle is not eligible")
        if self.completeness not in {"COMPLETE", "PARTIAL"}:
            raise ValueError("manifest completeness is invalid")


@dataclass(frozen=True, slots=True)
class ObjectMembership:
    manifest: ManifestBinding
    object_kind: str
    object_identity: str
    object_version: int
    artifact_id: str
    artifact_version: int
    state: MembershipState = MembershipState.MATERIALIZED
    valid_from: datetime | None = None
    tombstoned_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.object_version < 1 or self.artifact_version < 1:
            raise ValueError("membership versions must be positive")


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


def activate_projection(
    current: CurrentScopeProjection | None,
    manifest: ManifestBinding,
    memberships: tuple[ObjectMembership, ...],
    *,
    receipt_id: str,
    receipt_checksum: str,
    expected_projection_version: int,
    correlation_id: str,
    now: datetime | None = None,
) -> tuple[CurrentScopeProjection, tuple[ObjectMembership, ...]]:
    actual_projection_version = current.projection_version if current else 0
    if actual_projection_version != expected_projection_version:
        raise VisibilityConflict()
    if current and manifest.manifest_version < current.manifest_version:
        raise HeadRegression()
    if any(item.manifest.organization_id != manifest.organization_id for item in memberships):
        raise VisibilityConflict("membership tenant mismatch")
    applied_at = now or datetime.now(UTC)
    changed = tuple(
        replace(
            item,
            state=(
                MembershipState.CURRENT
                if item.manifest.manifest_id == manifest.manifest_id
                else MembershipState.HISTORICAL
                if item.state is MembershipState.CURRENT
                else item.state
            ),
            valid_from=(
                applied_at if item.manifest.manifest_id == manifest.manifest_id else item.valid_from
            ),
        )
        for item in memberships
    )
    projection = CurrentScopeProjection(
        manifest.organization_id,
        manifest.scope_key,
        manifest.manifest_id,
        manifest.manifest_version,
        manifest.manifest_checksum,
        receipt_id,
        receipt_checksum,
        actual_projection_version + 1,
        applied_at,
        correlation_id,
    )
    return projection, changed


def revoke_memberships(
    projection: CurrentScopeProjection,
    memberships: tuple[ObjectMembership, ...],
    *,
    expected_projection_version: int,
    now: datetime | None = None,
) -> tuple[CurrentScopeProjection, tuple[ObjectMembership, ...]]:
    if projection.projection_version != expected_projection_version:
        raise VisibilityConflict()
    revoked_at = now or datetime.now(UTC)
    changed = tuple(
        replace(item, state=MembershipState.REVOKED, tombstoned_at=revoked_at)
        if item.manifest.manifest_id == projection.manifest_id
        and item.state in {MembershipState.CURRENT, MembershipState.MATERIALIZED}
        else item
        for item in memberships
    )
    return replace(projection, projection_version=projection.projection_version + 1), changed


__all__ = [
    "CurrentScopeProjection",
    "ManifestBinding",
    "MembershipState",
    "ObjectMembership",
    "activate_projection",
    "revoke_memberships",
]
