# ruff: noqa: ANN001

from dataclasses import replace
from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)


def _artifact(identifier: int, kind: str) -> ImmutableArtifactReferenceV1:
    return ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=identifier),
        artifact_kind=kind,
        artifact_version=1,
        checksum_sha256=f"{identifier:x}".rjust(64, "0"),
    )


def test_m05_waits_for_explicit_cohort_dispatch(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run_id = receipt.processing_run_id
    assert run_id is not None
    assert workflow_composition.dispatch_ready_steps(manifest_event.organization_id, run_id) == 1

    read_step = next(
        step
        for step in workflow_composition.store.list_steps(manifest_event.organization_id, run_id)
        if step.node_key.endswith(":read")
    )
    read_key = (manifest_event.organization_id, read_step.step_run_id)
    workflow_composition.store.steps[read_key] = replace(
        read_step,
        state="SUCCEEDED",
        revision=read_step.revision + 1,
        output_artifacts=(_artifact(101, "STRUCTURED_RECORDS"),),
    )
    assert workflow_composition.dispatch_ready_steps(manifest_event.organization_id, run_id) == 1

    normalize_step = next(
        step
        for step in workflow_composition.store.list_steps(manifest_event.organization_id, run_id)
        if step.node_key.endswith(":normalize")
    )
    normalize_key = (manifest_event.organization_id, normalize_step.step_run_id)
    workflow_composition.store.steps[normalize_key] = replace(
        normalize_step,
        state="SUCCEEDED",
        revision=normalize_step.revision + 1,
        output_artifacts=(_artifact(102, "NORMALIZATION_BATCH"),),
    )

    assert workflow_composition.dispatch_ready_steps(manifest_event.organization_id, run_id) == 0
    entity_step = next(
        step
        for step in workflow_composition.store.list_steps(manifest_event.organization_id, run_id)
        if step.node_key.endswith(":entities")
    )
    assert entity_step.state == "PENDING"

    assert (
        workflow_composition.dispatch_ready_steps(
            manifest_event.organization_id,
            run_id,
            allowed_manual_modules=frozenset({"L2-M05"}),
        )
        == 1
    )
    delivery = workflow_composition.store.list_deliveries(manifest_event.organization_id, run_id)[
        -1
    ]
    assert ProcessingStepCommandV1.model_validate_json(delivery.payload).target_module == "L2-M05"


def test_opening_the_m05_gate_renews_a_deadline_consumed_while_waiting(
    workflow_composition, manifest_event
) -> None:
    """The operator wait before M05 must not count against the processing window."""
    from datetime import datetime, timedelta

    from data_platform.layer2_processing.m01_processing_workflow.application.commands.start_entity_resolution import (
        StartEntityResolution,
    )

    receipt = workflow_composition.consume_manifest(manifest_event)
    run_id = receipt.processing_run_id
    assert run_id is not None
    organization_id = manifest_event.organization_id
    original = workflow_composition.store.get_run(organization_id, run_id)
    assert original is not None

    class _Later:
        def now(self) -> datetime:  # the gate opens 11 hours after the run started
            return manifest_event.occurred_at + timedelta(hours=11)

    gate = StartEntityResolution(
        workflow_composition.uow_factory,
        workflow_composition.dispatch_ready_steps,
        _Later(),
        timedelta(hours=12),
    )
    gate._renew_deadlines(organization_id, (run_id,))
    renewed = workflow_composition.store.get_run(organization_id, run_id)
    assert renewed is not None
    assert renewed.deadline_at == manifest_event.occurred_at + timedelta(hours=23)
    assert renewed.revision == original.revision + 1

    # Opening it again earlier than the renewed window never shortens it.
    gate._renew_deadlines(organization_id, (run_id,))
    assert workflow_composition.store.get_run(organization_id, run_id) == renewed
