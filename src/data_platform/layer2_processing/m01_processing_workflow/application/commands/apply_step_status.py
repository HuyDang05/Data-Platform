"""Apply a versioned downstream status using revision and fencing guards."""

from dataclasses import replace
from datetime import timedelta

from data_platform.layer2_processing.m01_processing_workflow.application.propagation import (
    propagate_dependency_failures,
    terminalize_run_if_complete,
)
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    TERMINAL_RUN_STATES,
    TERMINAL_STEP_STATES,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import (
    QuarantineError,
    WorkflowError,
)
from data_platform.layer2_processing.m01_processing_workflow.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import ProcessingStepStatusV1

#: Liveness window of a running step; workers renew it with CHECKPOINTED
#: heartbeats.  A crashed worker is detected and retried after this window.
EXECUTION_LEASE = timedelta(minutes=15)


class ApplyStepStatus:
    def __init__(
        self, uow_factory: UnitOfWorkFactory, execution_lease: timedelta = EXECUTION_LEASE
    ) -> None:
        self._uow_factory = uow_factory
        self._execution_lease = execution_lease

    def __call__(self, status: ProcessingStepStatusV1) -> bool:
        with self._uow_factory() as uow:
            step = uow.store.get_step(status.organization_id, status.step_run_id)
            if step is None or step.run_id != status.run_id:
                raise WorkflowError("L2-M01-NOT-FOUND", "NON_RETRYABLE")
            run = uow.store.get_run(status.organization_id, status.run_id)
            if run is None:
                raise WorkflowError("L2-M01-NOT-FOUND", "NON_RETRYABLE")
            if run.state in TERMINAL_RUN_STATES or step.state in TERMINAL_STEP_STATES:
                return False
            snapshot = uow.store.get_snapshot(status.organization_id, run.snapshot_id)
            if snapshot is None:
                raise WorkflowError("L2-M01-SNAPSHOT-NOT-FOUND", "QUARANTINED")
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
            budget_exhausted = (
                target == "RETRY_WAIT" and step.attempt >= snapshot.max_attempts_per_step
            )
            if budget_exhausted:
                target = "FAILED"
            changed = (
                step
                if target == step.state
                else step.transition(target, expected_revision=step.revision)
            )
            if status.state in {"RUNNING", "CHECKPOINTED"} and target == "RUNNING":
                # The execution lease starts when a worker actually picks the
                # command up (and is renewed by heartbeats).  Time the command
                # spent queued behind other work must not eat into it.
                changed = replace(
                    changed,
                    revision=changed.revision + 1,
                    lease_expires_at=min(
                        status.occurred_at + self._execution_lease, run.deadline_at
                    ),
                )
            changed = replace(
                changed,
                checkpoint_reference_id=status.checkpoint.checkpoint_reference_id
                if status.checkpoint
                else changed.checkpoint_reference_id,
                effect_receipt_id=status.effect_receipt_id or changed.effect_receipt_id,
                output_artifacts=status.output_artifacts or changed.output_artifacts,
                terminal_reason_code=(
                    "L2-M01-ATTEMPT-BUDGET-EXHAUSTED"
                    if budget_exhausted
                    else status.reason_code
                    if target in {"FAILED", "CANCELLED", "QUARANTINED"}
                    else changed.terminal_reason_code
                ),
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
            effective_steps = {
                item.node_key: changed if item.step_run_id == changed.step_run_id else item
                for item in uow.store.list_steps(status.organization_id, status.run_id)
            }
            effective_steps = propagate_dependency_failures(
                uow.store, status.organization_id, snapshot, effective_steps
            )
            terminalize_run_if_complete(uow.store, run, tuple(effective_steps.values()), snapshot)
            uow.commit()
            return True


__all__ = ["ApplyStepStatus"]
