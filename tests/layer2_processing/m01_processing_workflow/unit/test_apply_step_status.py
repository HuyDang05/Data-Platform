# ruff: noqa: ANN001

from dataclasses import replace
from datetime import timedelta
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CorrelationV1,
    ProcessingStepStatusV1,
)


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


def test_terminal_upstream_failure_blocks_transitive_successors_and_fails_run(
    workflow_composition, manifest_event
) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    assert receipt.processing_run_id is not None
    workflow_composition.dispatch_ready_steps(
        manifest_event.organization_id, receipt.processing_run_id
    )
    steps = workflow_composition.store.list_steps(
        manifest_event.organization_id, receipt.processing_run_id
    )
    upstream = next(step for step in steps if step.node_key.endswith(":read"))
    status = ProcessingStepStatusV1(
        status_id=UUID(int=92),
        command_id=UUID(int=93),
        organization_id=manifest_event.organization_id,
        run_id=receipt.processing_run_id,
        step_run_id=upstream.step_run_id,
        producer_module="L2-M02",
        state="NON_RETRYABLE_FAILED",
        attempt=upstream.attempt,
        fencing_token=upstream.fencing_token,
        retryable=False,
        reason_code="L2-M02-SOURCE-UNAVAILABLE",
        checkpoint=None,
        output_artifacts=(),
        evidence=(),
        effect_receipt_id=None,
        occurred_at=manifest_event.occurred_at,
        correlation=CorrelationV1(
            correlation_id=manifest_event.correlation_id, causation_id=UUID(int=93)
        ),
    )
    assert workflow_composition.apply_step_status(status)
    changed = workflow_composition.store.list_steps(
        manifest_event.organization_id, receipt.processing_run_id
    )
    assert next(step for step in changed if step.node_key.endswith(":normalize")).state == (
        "BLOCKED"
    )
    assert next(step for step in changed if step.node_key.endswith(":entities")).state == "BLOCKED"
    run = workflow_composition.store.get_run(
        manifest_event.organization_id, receipt.processing_run_id
    )
    assert run is not None and run.state == "FAILED"


def _running_status(manifest_event, run_id, step, *, occurred_at) -> ProcessingStepStatusV1:
    return ProcessingStepStatusV1(
        status_id=UUID(int=94),
        command_id=UUID(int=95),
        organization_id=manifest_event.organization_id,
        run_id=run_id,
        step_run_id=step.step_run_id,
        producer_module="L2-M02",
        state="RUNNING",
        attempt=step.attempt,
        fencing_token=step.fencing_token,
        retryable=False,
        reason_code=None,
        checkpoint=None,
        output_artifacts=(),
        evidence=(),
        effect_receipt_id=None,
        occurred_at=occurred_at,
        correlation=CorrelationV1(
            correlation_id=manifest_event.correlation_id, causation_id=UUID(int=95)
        ),
    )


def test_queued_dispatch_is_not_recovered_as_lost_before_broker_redelivery(
    workflow_composition, manifest_event
) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run_id = receipt.processing_run_id
    workflow_composition.dispatch_ready_steps(manifest_event.organization_id, run_id)
    dispatched = next(
        step
        for step in workflow_composition.store.list_steps(manifest_event.organization_id, run_id)
        if step.state == "DISPATCHED"
    )

    recovered = workflow_composition.recover_leases(
        manifest_event.organization_id,
        run_id,
        now=manifest_event.occurred_at + timedelta(minutes=20),
    )

    assert recovered == 0
    assert dispatched.lease_expires_at >= manifest_event.occurred_at + timedelta(hours=1)


def test_running_status_starts_a_fresh_execution_lease(
    workflow_composition, manifest_event
) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run_id = receipt.processing_run_id
    workflow_composition.dispatch_ready_steps(manifest_event.organization_id, run_id)
    dispatched = next(
        step
        for step in workflow_composition.store.list_steps(manifest_event.organization_id, run_id)
        if step.state == "DISPATCHED"
    )
    started_at = manifest_event.occurred_at + timedelta(minutes=30)

    assert workflow_composition.apply_step_status(
        _running_status(manifest_event, run_id, dispatched, occurred_at=started_at)
    )

    running = workflow_composition.store.get_step(
        manifest_event.organization_id, dispatched.step_run_id
    )
    assert running.state == "RUNNING"
    assert running.lease_expires_at == started_at + timedelta(minutes=15)
    # A worker that dies after starting is still detected after one lease.
    assert (
        workflow_composition.recover_leases(
            manifest_event.organization_id,
            run_id,
            now=started_at + timedelta(minutes=16),
        )
        == 1
    )
