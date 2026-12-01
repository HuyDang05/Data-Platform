"""Immutable fixture-scoped policy reader for local-candidate evidence only."""

from __future__ import annotations

from types import MappingProxyType

from data_platform.layer4_access.m08_access_policy.public.v1 import PolicySnapshotV1


class InMemoryPolicyCatalog:
    def __init__(self, policies: tuple[PolicySnapshotV1, ...]) -> None:
        index = {item.organization_id: item for item in policies}
        if len(index) != len(policies) or any(
            item.source_kind != "POC_FIXTURE" for item in policies
        ):
            raise ValueError("PoC catalog accepts one fixture policy per organization")
        self._policies = MappingProxyType(index)

    async def read_active(self, organization_id: str) -> PolicySnapshotV1 | None:
        return self._policies.get(organization_id)

    async def observe(self, policy_id: str) -> tuple[int, str, str]:
        for item in self._policies.values():
            if item.policy_id == policy_id:
                state = (
                    "REVOKED"
                    if item.revoked_at is not None or not item.active
                    else "STILL_ELIGIBLE"
                )
                return item.revision, item.checksum, state
        return 1, "sha256:" + "0" * 64, "UNVERIFIABLE"
