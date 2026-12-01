"""Manifest membership and current-scope CAS transitions."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from .errors import GraphDomainError, GraphErrorCode


class MembershipState(StrEnum):
    MATERIALIZED = "MATERIALIZED"
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    REVOKED = "REVOKED"


@dataclass(frozen=True, slots=True)
class ScopeProjection:
    organization_id: str
    scope_key: str
    manifest_id: str | None = None
    manifest_version: int | None = None
    manifest_checksum: str | None = None
    projection_version: int = 0
    state: MembershipState = MembershipState.MATERIALIZED

    def activate(
        self,
        *,
        manifest_id: str,
        manifest_version: int,
        manifest_checksum: str,
        expected_previous_manifest_version: int | None,
        expected_projection_version: int,
    ) -> ScopeProjection:
        if expected_projection_version != self.projection_version:
            raise GraphDomainError(GraphErrorCode.STALE_PROJECTION, "projection CAS is stale")
        if expected_previous_manifest_version != self.manifest_version:
            raise GraphDomainError(GraphErrorCode.STALE_PROJECTION, "previous head does not match")
        if self.manifest_version is not None and manifest_version < self.manifest_version:
            raise GraphDomainError(
                GraphErrorCode.STALE_PROJECTION, "manifest version cannot regress"
            )
        return replace(
            self,
            manifest_id=manifest_id,
            manifest_version=manifest_version,
            manifest_checksum=manifest_checksum,
            projection_version=self.projection_version + 1,
            state=MembershipState.CURRENT,
        )

    def revoke(self, expected_projection_version: int) -> ScopeProjection:
        if expected_projection_version != self.projection_version:
            raise GraphDomainError(GraphErrorCode.STALE_PROJECTION, "projection CAS is stale")
        return replace(
            self,
            projection_version=self.projection_version + 1,
            state=MembershipState.REVOKED,
        )

    def require_current_token(self, token: str) -> None:
        if self.state != MembershipState.CURRENT or self.manifest_checksum != token:
            raise GraphDomainError(
                GraphErrorCode.VISIBILITY_LAG, "current projection is not ready", True
            )


__all__ = ["MembershipState", "ScopeProjection"]
