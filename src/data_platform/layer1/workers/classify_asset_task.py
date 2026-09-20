"""CLASSIFY_ASSET worker dispatch into execute-classification."""

from __future__ import annotations

from typing import TYPE_CHECKING

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.domain.operation import OperationRun, OperationState

if TYPE_CHECKING:
    from data_platform.layer1.workers.operation_task import OperationWorkerOutcome


class ClassifyAssetTaskHandler:
    def __init__(self, executor: ExecuteClassification | None = None) -> None:
        self._executor = executor

    def execute(
        self,
        run: OperationRun,
        message: Layer1OperationTaskV3,
    ) -> OperationWorkerOutcome:
        from data_platform.layer1.workers.operation_task import OperationWorkerOutcome

        if self._executor is None:
            return OperationWorkerOutcome("claimed", run.id, run.execution_attempt_count, True)
        if run.terminal or run.state in {
            OperationState.CANCEL_REQUESTED,
            OperationState.CANCELLED,
        }:
            return OperationWorkerOutcome("terminal", run.id, run.execution_attempt_count, True)
        outcome = self._executor.execute(run, message)
        return OperationWorkerOutcome(
            outcome.status,
            outcome.run_id,
            outcome.attempt,
            outcome.effective_result,
        )
