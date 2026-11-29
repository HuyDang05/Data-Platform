"""Resolve the Layer 1 provenance of source references recorded at planning time.

Planning records every source reference of a manifest as ``UNRESOLVED`` (the provider identity
is never fabricated there). This use case asks Layer 1, outside any catalog transaction, which
published asset each reference is and records the safe provenance, so lineage shows the source
as VERIFIED instead of PARTIAL. A reference Layer 1 does not know stays UNRESOLVED and is
retried on the next run.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime

from ...ports.source_provenance import SourceProvenanceResolver, SourceReferenceStore

Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ResolveSourceReferences:
    def __init__(
        self,
        store: SourceReferenceStore,
        resolve: SourceProvenanceResolver,
        *,
        batch: int = 500,
        clock: Clock = _utc_now,
    ) -> None:
        if not 1 <= batch <= 5000:
            raise ValueError("invalid source resolution batch")
        self._store = store
        self._resolve = resolve
        self._batch = batch
        self._clock = clock

    def execute(self) -> dict[str, int]:
        pending = self._store.unresolved(self._batch)  # read, then release the connection
        by_organization: dict[str, list[str]] = defaultdict(list)
        for organization_id, reference_id in pending:
            by_organization[organization_id].append(reference_id)
        resolved = 0
        for organization_id, reference_ids in by_organization.items():
            known = self._resolve(organization_id, reference_ids)  # Layer 1, no catalog session
            if known:
                resolved += self._store.mark_resolved(organization_id, known, self._clock())
        return {
            "scanned": len(pending),
            "resolved": resolved,
            "unresolved": len(pending) - resolved,
        }


__all__ = ["ResolveSourceReferences"]
