"""Apply generation-aware V2 step status with fence guards."""

from dataclasses import replace

from data_platform.layer2.processing_workflow.domain import TERMINAL_STEP_STATES
from data_platform.layer2.processing_workflow.domain.errors import (
    QuarantineError,
    WorkflowError,
)
from data_platform.layer2.processing_workflow.ports import UnitOfWorkFactory
from data_platform.layer2.processing_workflow.public.v2 import ProcessingStepStatusV2


class ApplyStepStatusV2:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, status: ProcessingStepStatusV2) -> bool:
        with self._uow_factory() as uow:
            step = uow.store.get_step(status.organization_id, status.step_id)
            if step is None or step.run_id != status.run_id:
                raise WorkflowError("L2-M01-NOT-FOUND", "NON_RETRYABLE")
            if step.state in TERMINAL_STEP_STATES:
                return False
            if status.fencing_token < step.fencing_token:
                return False
            if status.fencing_token > step.fencing_token:
                raise QuarantineError("L2-M01-INVALID-FENCE")
            target = {
                "ACCEPTED": "RUNNING",
                "RUNNING": "RUNNING",
                "WAITING_REVIEW": "WAITING_REVIEW",
                "REWORK_REQUIRED": "REWORK_REQUIRED",
                "SEALED": "SUCCEEDED",
                "FAILED_RETRYABLE": "RETRY_WAIT",
                "FAILED_TERMINAL": "FAILED",
                "CANCELLED": "CANCELLED",
            }[status.state]
            changed = (
                step
                if target == step.state
                else step.transition(target, expected_revision=step.revision)
            )
            changed = replace(
                changed,
                effect_receipt_id=(
                    status.output_batch.checksum
                    if status.output_batch is not None
                    else changed.effect_receipt_id
                ),
                terminal_reason_code=(
                    status.reason_code
                    if target in {"FAILED", "CANCELLED"}
                    else changed.terminal_reason_code
                ),
            )
            uow.store.save_step(status.organization_id, changed, expected_revision=step.revision)
            uow.commit()
            return True


__all__ = ["ApplyStepStatusV2"]
