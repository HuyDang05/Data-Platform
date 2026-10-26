# ruff: noqa: ANN001

from dataclasses import replace
from uuid import UUID

from data_platform.layer2.processing_workflow.public.v1 import CorrelationV1, ProcessingStepStatusV1


def test_stale_fencing_status_is_an_audited_noop(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    step = next(iter(workflow_composition.store.steps.values()))
    dispatched = replace(step, state="DISPATCHED", attempt=1, fencing_token=2, revision=2)
    workflow_composition.store.steps[(manifest_event.organization_id, step.step_run_id)] = (
        dispatched
    )
    status = ProcessingStepStatusV1(
        status_id=UUID(int=90),
        command_id=UUID(int=91),
        organization_id=manifest_event.organization_id,
        run_id=receipt.processing_run_id,
        step_run_id=step.step_run_id,
        producer_module="L2-M02",
        state="RUNNING",
        attempt=1,
        fencing_token=1,
        retryable=False,
        reason_code=None,
        checkpoint=None,
        output_artifacts=(),
        evidence=(),
        effect_receipt_id=None,
        occurred_at=manifest_event.occurred_at,
        correlation=CorrelationV1(
            correlation_id=manifest_event.correlation_id, causation_id=UUID(int=91)
        ),
    )
    assert workflow_composition.apply_step_status(status) is False
    assert (
        workflow_composition.store.get_step(
            manifest_event.organization_id, step.step_run_id
        ).revision
        == 2
    )
