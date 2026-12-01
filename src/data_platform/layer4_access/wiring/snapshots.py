"""M01 ``HeadPort`` over the real L4-M06 snapshot authority (L3-M04 serving heads)."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from typing import Any

from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DependencyUnavailable,
    SnapshotUnavailable,
)
from data_platform.layer4_access.m01_unified_access.domain.snapshots import (
    SnapshotBinding,
    SnapshotSet,
)
from data_platform.layer4_access.m01_unified_access.ports.policy import AuthorizedContext
from data_platform.layer4_access.m06_metadata_lineage_retriever.composition import (
    MetadataLineageRetrieverFacade,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1.authority import (
    SnapshotAuthorityRequestV1,
    SnapshotAuthorityResultV1,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1.common import (
    VerifiedSnapshotBindingV1,
)

from .grant import RequestGrant

_CAPABILITY = {
    "producer_contract": "data-platform.l3.m04.head-read.v1",
    "producer_version": "1.0",
    "producer_checksum": "4" * 64,
    "state": "AVAILABLE",
    "supported_operations": ["RESOLVE_CURRENT", "REVALIDATE"],
    "supported_selector_modes": ["CURRENT"],
    "receipt_attestation": "COMPLETE",
}
_BUDGET = {"remaining_deadline_ms": 10_000, "port_timeout_ms": 5000, "max_attempts": 1}
_MAX_PENDING = 256


def _binding(value: VerifiedSnapshotBindingV1) -> SnapshotBinding:
    return SnapshotBinding(
        organization_id=value.organization_id,
        scope_key=value.scope_key,
        manifest_id=value.manifest_id,
        manifest_version=value.manifest_version,
        manifest_checksum=value.manifest_checksum,
        receipt_id=value.receipt_id,
        receipt_checksum=value.receipt_checksum,
    )


def _raise_for(result: SnapshotAuthorityResultV1) -> None:
    status = result.status
    if status in {"SUCCEEDED", "STILL_ELIGIBLE"} and result.binding is not None:
        return
    if status == "DENIED":
        raise AccessDenied("snapshot authority denied the scope")
    if status in {"STORE_UNAVAILABLE", "DEADLINE_EXCEEDED"}:
        raise DependencyUnavailable("snapshot authority is unavailable")
    raise SnapshotUnavailable("no eligible serving snapshot for a requested scope")


class M06SnapshotPort:
    def __init__(self, authority: MetadataLineageRetrieverFacade) -> None:
        self._authority = authority
        # snapshot root -> requests awaiting release revalidation (bounded). Concurrent requests
        # over the same heads share a root, so each one queues its own entry.
        self._pending: OrderedDict[str, list[tuple[RequestGrant, tuple[Any, ...]]]] = OrderedDict()

    def _request(
        self, grant: RequestGrant, operation: str, intent: dict[str, Any]
    ) -> SnapshotAuthorityRequestV1:
        return SnapshotAuthorityRequestV1.model_validate(
            {
                "request_id": grant.context.request_id,
                "correlation_id": grant.correlation_id,
                "operation": operation,
                "authorization": grant.m06_authorization(),
                "intent": intent,
                "capability": _CAPABILITY,
                "budget": {**_BUDGET, "max_calls": 2},
            }
        )

    async def resolve(self, context: AuthorizedContext) -> SnapshotSet:
        grant = context.opaque
        if not isinstance(grant, RequestGrant):
            raise AccessDenied("authorized context was not issued by the policy port")
        for scope in context.scopes:
            request = self._request(
                grant, "RESOLVE_CURRENT", {"mode": "CURRENT", "scope_key": scope}
            )
            result = await asyncio.to_thread(self._authority.authority, request)
            _raise_for(result)
            if result.binding is None:  # unreachable: _raise_for guards success
                raise SnapshotUnavailable("snapshot authority returned no binding")
            grant.bindings[scope] = result.binding
        snapshots = SnapshotSet.exact(
            context.scopes, tuple(_binding(item) for item in grant.bindings.values())
        )
        self._pending.setdefault(snapshots.root, []).append((grant, tuple(grant.bindings.values())))
        while len(self._pending) > _MAX_PENDING:
            self._pending.popitem(last=False)
        return snapshots

    async def revalidate(self, snapshots: SnapshotSet) -> None:
        queued = self._pending.get(snapshots.root)
        if not queued:
            raise SnapshotUnavailable("snapshot set was not resolved by this port")
        grant, bindings = queued.pop(0)
        if not queued:
            del self._pending[snapshots.root]
        for binding in bindings:
            request = self._request(
                grant, "REVALIDATE", {"mode": "REVALIDATE", "binding": binding.model_dump()}
            )
            result = await asyncio.to_thread(self._authority.authority, request)
            if result.status == "RETRY_WHOLE_REQUEST":
                raise SnapshotUnavailable("a serving head moved during the request")
            _raise_for(result)


__all__ = ["M06SnapshotPort"]
