"""Module-local M03 worker entrypoints; registration is explicit."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from data_platform.layer1.contracts.v2 import FileAssetReadRequestV2
from data_platform.layer2.document_extraction.application import UnitWork
from data_platform.layer2.document_extraction.application.commands import recover, seal_document
from data_platform.layer2.document_extraction.composition import DocumentExtractionComposition
from data_platform.layer2.document_extraction.domain import (
    CompleteDocument,
    ExtractionCheckpoint,
    ExtractionPolicy,
    ExtractionSession,
)
from data_platform.layer2.document_extraction.infrastructure.messaging import OutboxDispatcher
from data_platform.layer2.document_extraction.infrastructure.recovery import RecoveryScanner
from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepCommandV1


@dataclass(frozen=True, slots=True)
class DocumentExtractionTasks:
    composition: DocumentExtractionComposition

    def consume_command(self, command: ProcessingStepCommandV1) -> object:
        return self.composition.consume_step(command)

    def materialize(self, request: FileAssetReadRequestV2, policy: ExtractionPolicy) -> object:
        return self.composition.materialize_file(request, policy)

    def route(self, organization_id: str, verified: object, policy: ExtractionPolicy) -> object:
        from data_platform.layer2.document_extraction.application import VerifiedFile

        if not isinstance(verified, VerifiedFile):
            raise TypeError("verified file required")
        return self.composition.route_file(organization_id, verified, policy)

    def extract(self, work: UnitWork) -> object:
        return self.composition.extract_next_unit(work)

    def seal(self, document: CompleteDocument, batch_reference_id: UUID) -> object:
        return seal_document(document, batch_reference_id)

    def recover(
        self,
        session: ExtractionSession,
        checkpoint: ExtractionCheckpoint | None,
        *,
        now: datetime,
    ) -> object:
        return recover(session, checkpoint, now=now)

    @staticmethod
    def dispatch_outbox(dispatcher: OutboxDispatcher, *, limit: int = 100) -> int:
        return dispatcher.dispatch(limit=limit)

    @staticmethod
    def cleanup_orphans(scanner: RecoveryScanner, *, limit: int = 100) -> int:
        return scanner.cleanup(limit=limit)


__all__ = ["DocumentExtractionTasks"]
