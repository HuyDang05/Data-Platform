"""Apply a versioned downstream status using revision and fencing guards."""

from dataclasses import replace

from data_platform.layer2.processing_workflow.domain.errors import QuarantineError, WorkflowError
from data_platform.layer2.processing_workflow.ports import UnitOfWorkFactory
from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepStatusV1


class ApplyStepStatus:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, status: ProcessingStepStatusV1) -> bool:
        with self._uow_factory() as uow:
            step = uow.store.get_step(status.organization_id, status.step_run_id)
            if step is None or step.run_id != status.run_id:
                raise WorkflowError("L2-M01-NOT-FOUND", "NON_RETRYABLE")
            if status.fencing_token < step.fencing_token:
                return False
            if status.fencing_token > step.fencing_token:
                raise QuarantineError("L2-M01-INVALID-FENCE")
            target = {
                "RUNNING": "RUNNING",
                "CHECKPOINTED": "RUNNING",
                "SUCCEEDED": "SUCCEEDED",
                "RETRYABLE_FAILED": "RETRY_WAIT",
                "NON_RETRYABLE_FAILED": "FAILED",
                "CANCELLED": "CANCELLED",
                "QUARANTINED": "QUARANTINED",
                "REFERENCE_REVOKED": "QUARANTINED",
            }[status.state]
            changed = (
                step
                if target == step.state
                else step.transition(target, expected_revision=step.revision)
            )
            changed = replace(
                changed,
                checkpoint_reference_id=status.checkpoint.checkpoint_reference_id
                if status.checkpoint
                else changed.checkpoint_reference_id,
                effect_receipt_id=status.effect_receipt_id or changed.effect_receipt_id,
                output_artifacts=status.output_artifacts or changed.output_artifacts,
            )
            if status.effect_receipt_id is not None:
                uow.store.link_effect(
                    status.organization_id,
                    step.semantic_effect_key,
                    status.effect_receipt_id,
                )
            if status.checkpoint is not None:
                uow.store.save_checkpoint(
                    status.organization_id,
                    status.step_run_id,
                    status.checkpoint,
                )
            uow.store.save_step(status.organization_id, changed, expected_revision=step.revision)
            uow.commit()
            return True


__all__ = ["ApplyStepStatus"]
