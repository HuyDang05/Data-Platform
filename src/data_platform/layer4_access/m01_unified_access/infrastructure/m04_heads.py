"""Consumer adapter for the L4-M06 public snapshot authority result."""

from __future__ import annotations

from typing import Protocol

from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1.authority import (
    SnapshotAuthorityResultV1,
)

from ..domain.errors import SnapshotUnavailable
from ..domain.snapshots import SnapshotBinding, SnapshotSet
from ..ports.policy import AuthorizedContext


class M04PublicHeadClient(Protocol):
    async def resolve(
        self, scope_key: str, context: object | None
    ) -> SnapshotAuthorityResultV1: ...

    async def revalidate(self, binding: SnapshotBinding) -> SnapshotAuthorityResultV1: ...


def _sha(value: str) -> str:
    return value.removeprefix("sha256:")


def _binding(result: SnapshotAuthorityResultV1) -> SnapshotBinding:
    if result.status not in {"SUCCEEDED", "STILL_ELIGIBLE"} or result.binding is None:
        raise SnapshotUnavailable("snapshot authority rejected the binding")
    value = result.binding
    return SnapshotBinding(
        organization_id=value.organization_id,
        scope_key=value.scope_key,
        manifest_id=value.manifest_id,
        manifest_version=value.manifest_version,
        manifest_checksum=_sha(value.manifest_checksum),
        receipt_id=value.receipt_id,
        receipt_checksum=_sha(value.receipt_checksum),
    )


class M04HeadsAdapter:
    def __init__(self, client: M04PublicHeadClient) -> None:
        self._client = client

    async def resolve(self, context: AuthorizedContext) -> SnapshotSet:
        resolved: list[SnapshotBinding] = []
        for scope in context.scopes:
            resolved.append(_binding(await self._client.resolve(scope, context.opaque)))
        bindings = tuple(resolved)
        return SnapshotSet.exact(context.scopes, bindings)

    async def revalidate(self, snapshots: SnapshotSet) -> None:
        for item in snapshots.bindings:
            current = _binding(await self._client.revalidate(item))
            if current != item:
                raise SnapshotUnavailable("snapshot binding changed before release")


__all__ = ["M04HeadsAdapter", "M04PublicHeadClient"]
