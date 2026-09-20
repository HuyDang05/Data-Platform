"""CLASSIFY_ASSET worker dispatch into execute-classification."""

from __future__ import annotations

from typing import TYPE_CHECKING

from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.domain.operation import OperationRun

if TYPE_CHECKING:
    from data_platform.layer1.workers.operation_task import OperationWorkerOutcome


class ClassifyAssetTaskHandler:
    def execute(
        self,
        run: OperationRun,
        message: Layer1OperationTaskV3,
    ) -> OperationWorkerOutcome:
        from data_platform.layer1.workers.operation_task import OperationWorkerOutcome

        del message
        return OperationWorkerOutcome("claimed", run.id, run.execution_attempt_count, True)
