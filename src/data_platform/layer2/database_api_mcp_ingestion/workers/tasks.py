"""Module-local M02 worker entrypoints; registration is explicit."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from uuid import UUID

from data_platform.layer2.database_api_mcp_ingestion.composition import (
    DatabaseApiMcpIngestionComposition,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.messaging import (
    StatusOutboxDispatcher,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.recovery import (
    OrphanCleanupScanner,
)
from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepCommandV1


@dataclass(frozen=True, slots=True)
class DatabaseApiMcpIngestionTasks:
    composition: DatabaseApiMcpIngestionComposition

    def consume_command(self, command: ProcessingStepCommandV1) -> object:
        return self.composition.consume_step(command)

    def ingest_next(self, organization_id: str, session_id: UUID) -> object:
        return self.composition.ingest_next_batch(organization_id, session_id)

    def recover(self, organization_id: str, session_id: UUID) -> object:
        return self.composition.recover_ingestion(organization_id, session_id)

    def dispatch_outbox(
        self,
        payloads: Iterable[bytes],
        publish: Callable[[bytes], None],
        *,
        limit: int = 100,
    ) -> int:
        return StatusOutboxDispatcher(publish).dispatch(payloads, limit=limit)

    def cleanup_orphans(
        self,
        candidates: Iterable[tuple[str, str]],
        delete: Callable[[str, str], bool],
        *,
        limit: int = 100,
    ) -> int:
        return OrphanCleanupScanner(delete).run(candidates, limit=limit)


__all__ = ["DatabaseApiMcpIngestionTasks"]
