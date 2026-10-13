"""Stable, safe manifest/reference/health projections."""

from __future__ import annotations

from collections.abc import Sequence

from ...domain.manifests import SourceManifest
from ...domain.references import ReadReference


def stable_page[T](
    items: Sequence[T], *, offset: int, size: int
) -> tuple[tuple[T, ...], int | None]:
    if offset < 0 or not 1 <= size <= 200:
        raise ValueError("invalid page")
    page = tuple(items[offset : offset + size])
    next_offset = offset + len(page)
    return page, next_offset if next_offset < len(items) else None


def manifest_projection(manifest: SourceManifest) -> dict[str, object]:
    return {
        "manifest_id": str(manifest.manifest_id),
        "source_id": str(manifest.source_id),
        "version": manifest.version,
        "fingerprint": manifest.fingerprint,
        "status": "CURRENT" if manifest.current else "SUPERSEDED",
    }


def reference_projection(reference: ReadReference) -> dict[str, object]:
    return {
        "reference_id": str(reference.reference_id),
        "source_id": str(reference.source_id),
        "status": reference.state.value,
        "expires_at": reference.expires_at.isoformat(),
        "capabilities": sorted(reference.capabilities),
    }
