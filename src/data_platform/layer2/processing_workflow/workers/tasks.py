"""Side-effect-free worker entrypoints delegated to application use cases."""

from data_platform.layer1.contracts.v1 import EventEnvelopeV1
from data_platform.layer2.processing_workflow.composition import ProcessingWorkflowComposition


def consume_manifest_task(composition: ProcessingWorkflowComposition, payload: bytes) -> object:
    return composition.consume_manifest(EventEnvelopeV1.model_validate_json(payload))


__all__ = [
    "consume_manifest_task",
]
