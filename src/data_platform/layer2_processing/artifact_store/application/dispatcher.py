"""Bounded idempotent reference-only Layer 3 handoff dispatcher."""

from collections.abc import Callable

from data_platform.layer2_processing.artifact_store.infrastructure.db import SqlArtifactCatalog


class PublicationDispatcher:
    def __init__(self, catalog: SqlArtifactCatalog, publish: Callable[[bytes], bool]) -> None:
        self.catalog, self.publish = catalog, publish

    def dispatch(self, organization_id: str, *, limit: int = 100) -> int:
        if not 1 <= limit <= 100:
            raise ValueError("L2-PUBLICATION-DISPATCH-LIMIT-INVALID")
        sent = 0
        for handoff in self.catalog.pending_outbox(organization_id, limit):
            payload = handoff.model_dump_json().encode()
            if self.publish(payload):
                self.catalog.mark_dispatched(organization_id, handoff.handoff_id)
                sent += 1
        return sent


__all__ = ["PublicationDispatcher"]
