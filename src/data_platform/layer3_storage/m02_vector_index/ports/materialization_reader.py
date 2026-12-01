"""Source of exact write pages for one M04-routed artifact (adapter over public M07 V2).

The application never imports M07: an adapter translates the public V2 reader into
``VectorWriteRequestV1`` pages and verifies owner roots with the published M07 functions.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Protocol

from data_platform.layer3_storage.m02_vector_index.ports.metadata_authority import (
    MaterializationRoute,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import VectorWriteRequestV1


class VectorPageSource(Protocol):
    def pages(
        self, route: MaterializationRoute, *, start_page: int = 1
    ) -> Iterator[VectorWriteRequestV1]: ...


class OwnerRootVerifier(Protocol):
    """Re-derive an owner collection root from ordered owner row checksums.

    Returns ``None`` when the owner root is not reproducible from M02 rows alone (chunk-set roots
    include M07 exclusions) — then the V2 reader's own root verification is the authority.
    """

    def verify(
        self,
        *,
        group_kind: str,
        profile_kind: str | None,
        ordered_owner_checksums: tuple[str, ...],
        collection_root: str,
    ) -> bool | None: ...


__all__ = ["OwnerRootVerifier", "VectorPageSource"]
