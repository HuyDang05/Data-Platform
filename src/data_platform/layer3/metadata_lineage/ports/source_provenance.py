"""Ports of the source-reference resolution (who published the asset a lineage points to)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Protocol

#: ``(organization_id, asset ids) -> {asset_id: safe provenance}`` owned by Layer 1. Only
#: identifiers and kinds (connector, data kind, source and manifest identity) ever cross it.
SourceProvenanceResolver = Callable[[str, Sequence[str]], Mapping[str, Mapping[str, str]]]


class SourceReferenceStore(Protocol):
    def unresolved(self, limit: int) -> list[tuple[str, str]]:
        """``(organization_id, source_reference_id)`` still recorded as UNRESOLVED."""
        ...

    def mark_resolved(
        self, organization_id: str, resolved: Mapping[str, Mapping[str, str]], now: datetime
    ) -> int:
        """Record the provenance of still-UNRESOLVED references; returns rows updated."""
        ...


__all__ = ["SourceProvenanceResolver", "SourceReferenceStore"]
