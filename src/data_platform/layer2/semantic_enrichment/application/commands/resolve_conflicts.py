"""Resolve field candidates without silent overwrite."""

from datetime import datetime

from data_platform.layer2.semantic_enrichment.domain.conflicts import (
    ConflictRecord,
    FieldCandidate,
    choose_candidate,
)


class ResolveConflicts:
    def __call__(
        self, candidates: tuple[FieldCandidate, ...], event_time: datetime
    ) -> FieldCandidate | ConflictRecord | None:
        keys = {item.semantic_key for item in candidates}
        if len(keys) > 1:
            raise ValueError("one conflict group must share a semantic key")
        return choose_candidate(candidates, event_time)


__all__ = ["ResolveConflicts"]
