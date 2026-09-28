"""catalog_publish worker. Does not use OperationType or task v1-v3."""

from __future__ import annotations

from typing import TYPE_CHECKING

from data_platform.layer1.application.use_cases.dispatch_publication_outbox import (
    DispatchPublicationOutbox,
)
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7
from data_platform.layer1.domain.publication_states import PublicationStatus

if TYPE_CHECKING:
    from data_platform.layer1.workers.operation_task import OperationWorkerOutcome


class CatalogPublishTaskHandler:
    def __init__(
        self,
        executor: ExecutePublication | None = None,
        dispatcher: DispatchPublicationOutbox | None = None,
    ) -> None:
        self._executor = executor
        self._dispatcher = dispatcher

    def execute(self, message: CatalogPublicationTaskV7) -> OperationWorkerOutcome:
        from data_platform.layer1.workers.operation_task import OperationWorkerOutcome

        if self._executor is None:
            return OperationWorkerOutcome("rejected", message.publication_id, 0)
        publication = self._executor.execute(message.tenant_id, message.publication_id)
        if publication.status is PublicationStatus.SUCCEEDED and self._dispatcher is not None:
            self._dispatcher.execute(message.tenant_id, message.publication_id)
        succeeded = publication.status is PublicationStatus.SUCCEEDED
        status = "succeeded" if succeeded else publication.status.value.lower()
        return OperationWorkerOutcome(
            status,
            publication.id,
            publication.attempt_count,
            succeeded,
        )
