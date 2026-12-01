# ruff: noqa: ANN001

import json
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CheckpointReferenceV1,
    CorrelationV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)


def test_m01_retry_command_redelivers_m02_checkpoint_with_new_fence(
    workflow_composition,
    manifest_event,
) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    assert (
        workflow_composition.dispatch_ready_steps(
            manifest_event.organization_id, receipt.processing_run_id
        )
        >= 1
    )
    deliveries = workflow_composition.store.list_deliveries(
        manifest_event.organization_id, receipt.processing_run_id
    )
    initial = next(
        ProcessingStepCommandV1.model_validate_json(item.payload)
        for item in deliveries
        if json.loads(item.payload)["target_module"] == "L2-M02"
    )
    checkpoint = CheckpointReferenceV1(
        checkpoint_reference_id=UUID(int=701),
        owner_module="L2-M02",
        checkpoint_version="1.0",
        checkpoint_id="m02:session:1",
        checksum_sha256="d" * 64,
    )
    status = ProcessingStepStatusV1(
        status_id=UUID(int=702),
        command_id=initial.command_id,
        organization_id=manifest_event.organization_id,
        run_id=initial.context.run_id,
        step_run_id=initial.context.step_run_id,
        producer_module="L2-M02",
        state="RETRYABLE_FAILED",
        attempt=initial.attempt,
        fencing_token=initial.fencing_token,
        retryable=True,
        reason_code="L2-M02-SOURCE-UNAVAILABLE",
        checkpoint=checkpoint,
        output_artifacts=(),
        evidence=(),
        effect_receipt_id=None,
        occurred_at=manifest_event.occurred_at,
        correlation=CorrelationV1(
            correlation_id=manifest_event.correlation_id,
            causation_id=initial.command_id,
        ),
    )
    assert workflow_composition.apply_step_status(status)
    assert (
        workflow_composition.dispatch_ready_steps(
            manifest_event.organization_id, receipt.processing_run_id
        )
        >= 1
    )
    recovery = max(
        (
            ProcessingStepCommandV1.model_validate_json(item.payload)
            for item in workflow_composition.store.list_deliveries(
                manifest_event.organization_id, receipt.processing_run_id
            )
            if json.loads(item.payload)["target_module"] == "L2-M02"
        ),
        key=lambda item: item.attempt,
    )
    assert recovery.checkpoint == checkpoint
    assert recovery.semantic_effect_key == initial.semantic_effect_key
    assert recovery.fencing_token > initial.fencing_token
