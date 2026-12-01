# ruff: noqa: ANN001

from dataclasses import replace
from datetime import timedelta


def test_recovery_keeps_effect_key_and_fences_old_worker(
    workflow_composition, manifest_event
) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    step = next(iter(workflow_composition.store.steps.values()))
    running = replace(
        step,
        state="RUNNING",
        revision=2,
        attempt=1,
        fencing_token=1,
        lease_expires_at=manifest_event.occurred_at - timedelta(seconds=1),
    )
    workflow_composition.store.steps[(manifest_event.organization_id, step.step_run_id)] = running
    workflow_composition.recover_leases(
        manifest_event.organization_id, receipt.processing_run_id, now=manifest_event.occurred_at
    )
    retry = workflow_composition.store.get_step(manifest_event.organization_id, step.step_run_id)
    assert retry.semantic_effect_key == step.semantic_effect_key
    claimed = retry.claim(
        owner="replacement",
        expires_at=manifest_event.occurred_at + timedelta(minutes=5),
        max_attempts=3,
    )
    assert claimed.fencing_token > running.fencing_token
    assert not claimed.accepts_token(running.fencing_token)
