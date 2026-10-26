"""Side-effect-free worker entrypoints delegated to application use cases."""

from datetime import datetime
from uuid import UUID

from data_platform.layer1.contracts.v1 import EventEnvelopeV1
from data_platform.layer2.processing_workflow.composition import ProcessingWorkflowComposition
from data_platform.layer2.processing_workflow.public.v1 import (
    ProcessingStepStatusV1,
    WorkflowControlCommandV1,
)


def consume_manifest_task(composition: ProcessingWorkflowComposition, payload: bytes) -> object:
    return composition.consume_manifest(EventEnvelopeV1.model_validate_json(payload))


def apply_step_status_task(composition: ProcessingWorkflowComposition, payload: bytes) -> bool:
    return composition.apply_step_status(ProcessingStepStatusV1.model_validate_json(payload))


def control_run_task(composition: ProcessingWorkflowComposition, payload: bytes) -> object:
    return composition.control_run(WorkflowControlCommandV1.model_validate_json(payload))


def dispatch_ready_steps_task(
    composition: ProcessingWorkflowComposition, organization_id: str, run_id: UUID
) -> int:
    return composition.dispatch_ready_steps(organization_id, run_id)


def recover_leases_task(
    composition: ProcessingWorkflowComposition, organization_id: str, run_id: UUID, now: datetime
) -> int:
    return composition.recover_leases(organization_id, run_id, now=now)


__all__ = [
    "apply_step_status_task",
    "consume_manifest_task",
    "control_run_task",
    "dispatch_ready_steps_task",
    "recover_leases_task",
]
