"""Disabled-by-default composition root for L4-M08."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from .adapters import PocPolicyCatalog
from .application import PreAuthorize, RevalidateAuthority
from .application.ports import SnapshotAuthorityReader


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class UnavailableSnapshotAuthority(SnapshotAuthorityReader):
    async def observe_pins(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, str]:
        del organization_id
        return {manifest_id: "UNVERIFIABLE" for manifest_id in manifest_ids}


@dataclass(frozen=True, slots=True)
class AccessPolicyFacade:
    enabled: bool
    pre_authorize: PreAuthorize
    revalidate: RevalidateAuthority


def build_access_policy(*, catalog: PocPolicyCatalog, enabled: bool = False) -> AccessPolicyFacade:
    clock = SystemClock()
    return AccessPolicyFacade(
        enabled=enabled,
        pre_authorize=PreAuthorize(catalog, clock),
        revalidate=RevalidateAuthority(catalog, UnavailableSnapshotAuthority(), clock),
    )


__all__ = ["AccessPolicyFacade", "build_access_policy"]
