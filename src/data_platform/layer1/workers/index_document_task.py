"""INDEX_DOCUMENT worker dispatch. Parse/index execution lands in US1."""

from __future__ import annotations

from typing import TYPE_CHECKING

from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.domain.operation import OperationRun

if TYPE_CHECKING:
    from data_platform.layer1.workers.operation_task import OperationWorkerOutcome


class IndexDocumentTaskHandler:
    """Claimed INDEX_DOCUMENT runs wait here until execute-index is implemented."""

    def execute(
        self,
        run: OperationRun,
        message: Layer1OperationTaskV2,
    ) -> OperationWorkerOutcome:
        from data_platform.layer1.workers.operation_task import OperationWorkerOutcome

        del message
        return OperationWorkerOutcome(
            "claimed",
            run.id,
            run.execution_attempt_count,
            True,
        )
