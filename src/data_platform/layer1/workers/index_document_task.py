"""INDEX_DOCUMENT worker dispatch into execute-index."""

from __future__ import annotations

from typing import TYPE_CHECKING

from data_platform.layer1.application.use_cases.execute_index_document import ExecuteIndexDocument
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.domain.operation import OperationRun

if TYPE_CHECKING:
    from data_platform.layer1.workers.operation_task import OperationWorkerOutcome


class IndexDocumentTaskHandler:
    def __init__(self, executor: ExecuteIndexDocument | None = None) -> None:
        self._executor = executor

    def execute(
        self,
        run: OperationRun,
        message: Layer1OperationTaskV2,
    ) -> OperationWorkerOutcome:
        from data_platform.layer1.workers.operation_task import OperationWorkerOutcome

        if self._executor is None:
            return OperationWorkerOutcome("claimed", run.id, run.execution_attempt_count, True)
        outcome = self._executor.execute(run, message)
        return OperationWorkerOutcome(
            outcome.status,
            outcome.run_id,
            outcome.attempt,
            outcome.effective_result,
        )
