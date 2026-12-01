"""Serving head read: the M04 head plus the projection version each serving store exposes.

Readers of L3-M01 and L3-M02 must present the exact ``projection_version`` of the scope they read
(a CURRENT visibility tuple). M04 owns the head but not the store projections, so the head is read
first in its own transaction (the catalog session is released) and each serving store is then
asked for its current projection through the same visibility port M04 uses to activate heads.

A store that never activated the scope is not serving it (e.g. L3-M02 for a structured-only
Mongo scope) and is omitted. A store whose current projection is not the head manifest is
diverged (a head move is in progress or failed half way): the head is reported ``NOT_READY`` so no
reader is given a visibility tuple that a store would reject.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from ...public.v1.head import HeadReadRequestV1, HeadReadResultV1
from ...public.v1.visibility import StoreVisibilityV1

#: Stores whose reads are bound to a projection version (L3-M03 is bound to the manifest
#: checksum instead and is never asked, so a graph outage cannot block structured reads).
SERVING_PROJECTION_STORES = frozenset({"L3-M01", "L3-M02"})


class ResolveServingHead:
    def __init__(
        self,
        resolve_head: Callable[[HeadReadRequestV1], HeadReadResultV1],
        stores: Sequence[StoreVisibilityV1],
    ) -> None:
        self._resolve_head = resolve_head
        # A live sequence: the runtime registers stores after composing M04.
        self._stores = stores

    def execute(self, request: HeadReadRequestV1) -> HeadReadResultV1:
        result = self._resolve_head(request)
        if result.status != "CURRENT":
            return result
        versions: dict[str, int] = {}
        for store in self._stores:
            module = store.store_module
            if module not in SERVING_PROJECTION_STORES:
                continue
            current = store.current(result.organization_id, result.scope_key)
            if current.manifest_id is None:
                continue
            if (current.manifest_id, current.manifest_version) != (
                result.manifest_id,
                result.manifest_version,
            ) or current.projection_version < 1:
                return HeadReadResultV1(
                    organization_id=result.organization_id,
                    scope_key=result.scope_key,
                    status="NOT_READY",
                    safe_error_code=f"STORE_PROJECTION_DIVERGED:{module}",
                )
            versions[module] = current.projection_version
        if not versions:
            return HeadReadResultV1(
                organization_id=result.organization_id,
                scope_key=result.scope_key,
                status="NOT_READY",
                safe_error_code="NO_SERVING_PROJECTION",
            )
        return result.model_copy(update={"store_projection_versions": versions})


__all__ = ["SERVING_PROJECTION_STORES", "ResolveServingHead"]
