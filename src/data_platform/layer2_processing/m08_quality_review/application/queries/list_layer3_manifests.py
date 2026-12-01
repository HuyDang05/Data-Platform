"""Bounded, tenant-bound published-manifest cursor for L3-M04 reconciliation.

The cursor is a keyset over the owner's manifest rows (insertion position, manifest id) and only
lists manifests that reached a public lifecycle (PUBLISHED/SUPERSEDED/REVOKED). It is opaque but
tenant-bound: a cursor issued for one organization is rejected for another.
"""

from __future__ import annotations

import base64
import json
from typing import Literal, Protocol

from data_platform.layer2_processing.m08_quality_review.domain.manifests import ArtifactManifest
from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    PublishedManifestCursorItemV2,
    PublishedManifestCursorPageV2,
    PublishedManifestCursorRequestV2,
    PublishedManifestLifecycleItemV2,
    PublishedManifestLifecyclePageV2,
    PublishedManifestLifecycleRequestV2,
)

PUBLIC_LIFECYCLES: tuple[Literal["PUBLISHED", "SUPERSEDED", "REVOKED"], ...] = (
    "PUBLISHED",
    "SUPERSEDED",
    "REVOKED",
)
_CURSOR_VERSION = "m08c1"


class ManifestIndex(Protocol):
    def list_manifest_page(
        self,
        organization_id: str,
        *,
        after: tuple[str, str] | None,
        states: tuple[str, ...],
        limit: int,
    ) -> tuple[tuple[str, ArtifactManifest], ...]: ...

    def manifest_states(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, str]]: ...


def encode_cursor(organization_id: str, position: str, manifest_id: str) -> str:
    body = json.dumps([_CURSOR_VERSION, organization_id, position, manifest_id]).encode()
    return base64.urlsafe_b64encode(body).decode().rstrip("=")


def decode_cursor(organization_id: str, cursor: str) -> tuple[str, str]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        version, owner, position, manifest_id = json.loads(base64.urlsafe_b64decode(padded))
    except (ValueError, TypeError) as error:
        raise ValueError("L2-M08-CURSOR-INVALID") from error
    if version != _CURSOR_VERSION or owner != organization_id:
        raise ValueError("L2-M08-CURSOR-INVALID")
    return str(position), str(manifest_id)


class ListLayer3Manifests:
    def __init__(self, index: ManifestIndex) -> None:
        self._index = index

    def list_published(
        self, request: PublishedManifestCursorRequestV2
    ) -> PublishedManifestCursorPageV2:
        after = (
            None
            if request.cursor is None
            else decode_cursor(request.organization_id, request.cursor)
        )
        rows = self._index.list_manifest_page(
            request.organization_id,
            after=after,
            states=PUBLIC_LIFECYCLES,
            limit=request.page_size,
        )
        items = []
        for _position, manifest in rows:
            if manifest.organization_id != request.organization_id:
                raise ValueError("L2-M08-ORGANIZATION-MISMATCH")
            items.append(
                PublishedManifestCursorItemV2(
                    manifest_id=manifest.manifest_id,
                    manifest_version=manifest.version,
                    content_checksum=manifest.content_checksum,
                    scope_key=manifest.scope_key,
                    lifecycle=manifest.lifecycle.value,  # type: ignore[arg-type]
                )
            )
        # The resume position after the last listed item (None only for an empty page): a
        # consumer keeps it and continues from there; fewer items than page_size = caught up.
        next_cursor = (
            encode_cursor(request.organization_id, rows[-1][0], rows[-1][1].manifest_id)
            if rows
            else None
        )
        return PublishedManifestCursorPageV2(
            organization_id=request.organization_id, items=tuple(items), next_cursor=next_cursor
        )

    def read_lifecycles(
        self, request: PublishedManifestLifecycleRequestV2
    ) -> PublishedManifestLifecyclePageV2:
        states = self._index.manifest_states(request.organization_id, request.manifest_ids)
        return PublishedManifestLifecyclePageV2(
            organization_id=request.organization_id,
            items=tuple(
                PublishedManifestLifecycleItemV2(
                    manifest_id=manifest_id,
                    manifest_version=version,
                    lifecycle=state,
                )
                for manifest_id, (version, state) in sorted(states.items())
                if state in PUBLIC_LIFECYCLES
            ),
        )


__all__ = ["ListLayer3Manifests", "ManifestIndex", "decode_cursor", "encode_cursor"]
