import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import SnapshotUnavailable
from data_platform.layer4_access.m01_unified_access.infrastructure.m04_heads import M04HeadsAdapter
from data_platform.layer4_access.m01_unified_access.ports import AuthorizedContext
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1.authority import (
    SnapshotAuthorityResultV1,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1.common import (
    VerifiedSnapshotBindingV1,
    VersionedRefV1,
)


def result(scope: str, *, checksum: str = "b" * 64) -> SnapshotAuthorityResultV1:
    return SnapshotAuthorityResultV1(
        request_id="request",
        correlation_id="correlation",
        operation="RESOLVE_CURRENT",
        status="SUCCEEDED",
        policy_ref=VersionedRefV1(id="policy", version=1, checksum="a" * 64),
        binding=VerifiedSnapshotBindingV1(
            binding_ref="binding",
            organization_id="org",
            scope_key=scope,
            selector_mode="CURRENT",
            manifest_id="manifest-" + scope,
            manifest_version=1,
            manifest_checksum=checksum,
            receipt_id="receipt-" + scope,
            receipt_checksum="c" * 64,
            head_token="head-ref",  # noqa: S106 - opaque public reference, not a secret
            store_projection_versions={"CURATED": 1},
            attestation_ref="attestation",
        ),
        safe_error=None,
        attempt_count=1,
        port_call_count=1,
    )


class Client:
    def __init__(self) -> None:
        self.changed = False

    async def resolve(self, scope: str, context: object) -> SnapshotAuthorityResultV1:
        return result(scope)

    async def revalidate(self, binding: object) -> SnapshotAuthorityResultV1:
        value = result(binding.scope_key, checksum="d" * 64 if self.changed else "b" * 64)
        return value.model_copy(update={"operation": "REVALIDATE", "status": "STILL_ELIGIBLE"})


def test_resolves_exact_multiple_scopes_and_detects_change() -> None:
    client = Client()
    adapter = M04HeadsAdapter(client)
    context = AuthorizedContext("d", "p", "1", "a" * 64, ("a", "b"))
    snapshots = asyncio.run(adapter.resolve(context))
    assert tuple(item.scope_key for item in snapshots.bindings) == ("a", "b")
    asyncio.run(adapter.revalidate(snapshots))
    client.changed = True
    with pytest.raises(SnapshotUnavailable):
        asyncio.run(adapter.revalidate(snapshots))
