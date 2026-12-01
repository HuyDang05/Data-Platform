# ruff: noqa: ANN001

from dataclasses import replace
from datetime import timedelta

from data_platform.layer2_processing.m01_processing_workflow.infrastructure.recovery import (
    LeaseRecoveryScanner,
)


def test_expired_lease_becomes_retryable(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    step = next(iter(workflow_composition.store.steps.values()))
    leased = replace(
        step,
        state="RUNNING",
        revision=2,
        attempt=1,
        fencing_token=1,
        lease_expires_at=manifest_event.occurred_at - timedelta(seconds=1),
    )
    workflow_composition.store.steps[(manifest_event.organization_id, step.step_run_id)] = leased
    assert (
        workflow_composition.recover_leases(
            manifest_event.organization_id,
            receipt.processing_run_id,
            now=manifest_event.occurred_at,
        )
        == 1
    )
    recovered = workflow_composition.store.get_step(
        manifest_event.organization_id, step.step_run_id
    )
    assert recovered.state == "RETRY_WAIT"
    assert recovered.fencing_token == 1


def test_recovery_scanner_is_bounded(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    scanner = LeaseRecoveryScanner(workflow_composition.recover_leases)
    assert (
        scanner.scan(
            manifest_event.organization_id,
            (receipt.processing_run_id,),
            now=manifest_event.occurred_at,
            limit=1000,
        )
        == 0
    )
