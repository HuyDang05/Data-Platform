# ruff: noqa: ANN001
"""The manual M06 gate: open it on M01-M06 runs, extend completed M01-M05 runs."""

from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID

import pytest

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.application import (
    StartSemanticEnrichment,
)
from data_platform.layer2_processing.m01_processing_workflow.composition import Uuid7Generator
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    WorkflowPolicy,
    build_snapshot,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)

POLICY = WorkflowPolicy(
    "thesis-m01-m06-v1",
    "1.0",
    "6" * 64,
    timedelta(hours=12),
    timedelta(minutes=15),
    3,
    7000,
    enable_m05=True,
    enable_m06=True,
    semantic_dependency_profile="M04_AND_M05",
    m06_activation="MANUAL",
)


def _artifact(identifier: int, kind: str) -> ImmutableArtifactReferenceV1:
    return ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=identifier),
        artifact_kind=kind,
        artifact_version=1,
        checksum_sha256=f"{identifier:x}".rjust(64, "0"),
    )


class _Clock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


def _complete_m05(workflow, organization_id: str, run_id: UUID, *, m05_done: bool = True) -> None:
    """Simulate a finished M01-M05 run: committed effects, SKIPPED semantics."""
    store = workflow.store
    kinds = {
        "read": "STRUCTURED_RECORDS",
        "normalize": "NORMALIZATION_BATCH",
        "entities": "ENTITY_RESOLUTION_BATCH",
    }
    for index, step in enumerate(store.list_steps(organization_id, run_id), start=1):
        suffix = step.node_key.rsplit(":", 1)[-1]
        key = (organization_id, step.step_run_id)
        if suffix in kinds and (m05_done or suffix != "entities"):
            store.steps[key] = replace(
                step,
                state="SUCCEEDED",
                revision=step.revision + 1,
                output_artifacts=(_artifact(100 + index, kinds[suffix]),),
            )
            store.link_effect(
                organization_id,
                step.semantic_effect_key,
                sha256(step.semantic_effect_key.encode()).hexdigest(),
            )
        elif suffix in {"semantics", "embedding"}:
            store.steps[key] = replace(step, state="SKIPPED", revision=step.revision + 1)
    run = store.get_run(organization_id, run_id)
    store.runs[(organization_id, run_id)] = replace(
        run, state="SUCCEEDED" if m05_done else "FAILED", revision=run.revision + 1
    )


def _gate(workflow, manifest_event) -> StartSemanticEnrichment:
    return StartSemanticEnrichment(
        workflow.uow_factory,
        workflow.dispatch_ready_steps,
        _Clock(manifest_event.occurred_at + timedelta(days=1)),
        Uuid7Generator(),
        POLICY,
    )


def test_new_policy_snapshot_has_a_manual_m06_gate_bound_to_m04_and_m05(manifest_event) -> None:
    snapshot = build_snapshot(
        snapshot_id=UUID(int=5),
        assets=manifest_event.payload.published_assets,
        read_reference=manifest_event.payload.read_reference,
        policy=POLICY,
        started_at=manifest_event.occurred_at,
    )
    asset_id = manifest_event.payload.published_assets[0].asset_id
    node = next(item for item in snapshot.nodes if item.node_key == f"{asset_id}:semantics")
    predecessors = {edge.predecessor for edge in snapshot.edges if edge.successor == node.node_key}

    assert node.activation_mode == "MANUAL"
    assert predecessors == {f"{asset_id}:normalize", f"{asset_id}:entities"}


def test_a_completed_m05_run_is_extended_without_recomputing_upstream(
    workflow_composition, manifest_event
) -> None:
    organization_id = manifest_event.organization_id
    run_id = workflow_composition.consume_manifest(manifest_event).processing_run_id
    _complete_m05(workflow_composition, organization_id, run_id)
    gate = _gate(workflow_composition, manifest_event)

    outcome = gate(organization_id, (run_id,))

    ((old, new),) = outcome.extended
    assert old == run_id and outcome.run_ids == (new,)
    store = workflow_composition.store
    extended = store.get_run(organization_id, new)
    snapshot = store.get_snapshot(organization_id, extended.snapshot_id)
    assert extended.replay_of_run_id == run_id
    assert snapshot.policy_id == "thesis-m01-m06-v1"
    steps = {
        item.node_key.rsplit(":", 1)[-1]: item for item in store.list_steps(organization_id, new)
    }
    original = {
        item.node_key.rsplit(":", 1)[-1]: item for item in store.list_steps(organization_id, run_id)
    }
    for suffix in ("read", "normalize", "entities"):
        assert steps[suffix].state == "SUCCEEDED"
        assert steps[suffix].semantic_effect_key == original[suffix].semantic_effect_key
        assert steps[suffix].output_artifacts == original[suffix].output_artifacts
    assert steps["semantics"].state == "DISPATCHED"
    assert outcome.dispatched_steps == 1
    delivery = store.list_deliveries(organization_id, new)[-1]
    command = ProcessingStepCommandV1.model_validate_json(delivery.payload)
    assert command.target_module == "L2-M06"
    assert {item.artifact_kind for item in command.input_artifacts} == {
        "NORMALIZATION_BATCH",
        "ENTITY_RESOLUTION_BATCH",
    }

    # A second click re-uses the extension instead of forking another run.
    again = gate(organization_id, (run_id,))
    assert again.run_ids == (new,)
    assert len(store.list_lineage(organization_id, extended.root_run_id)) == 2


def test_m06_refuses_to_start_before_the_m05_graph_is_complete(
    workflow_composition, manifest_event
) -> None:
    organization_id = manifest_event.organization_id
    run_id = workflow_composition.consume_manifest(manifest_event).processing_run_id
    _complete_m05(workflow_composition, organization_id, run_id, m05_done=False)

    with pytest.raises(WorkflowError) as blocked:
        _gate(workflow_composition, manifest_event)(organization_id, (run_id,))

    assert blocked.value.code == "L2-M06-ENTITY-RESOLUTION-INCOMPLETE"


def test_a_finished_m06_run_can_rerun_m06_only(workflow_composition, manifest_event) -> None:
    organization_id = manifest_event.organization_id
    run_id = workflow_composition.consume_manifest(manifest_event).processing_run_id
    _complete_m05(workflow_composition, organization_id, run_id)
    gate = _gate(workflow_composition, manifest_event)
    ((_, extended_id),) = gate(organization_id, (run_id,)).extended
    store = workflow_composition.store
    # M06 finished and the extended run succeeded.
    for step in store.list_steps(organization_id, extended_id):
        if step.node_key.endswith(":semantics"):
            store.steps[(organization_id, step.step_run_id)] = replace(
                step, state="SUCCEEDED", revision=step.revision + 1
            )
            store.link_effect(organization_id, step.semantic_effect_key, "r" * 64)
    extended = store.get_run(organization_id, extended_id)
    store.runs[(organization_id, extended_id)] = replace(
        extended, state="SUCCEEDED", revision=extended.revision + 1
    )

    outcome = gate(organization_id, (extended_id,))

    ((_, rerun_id),) = outcome.extended
    rerun = store.get_run(organization_id, rerun_id)
    assert rerun.snapshot_id == extended.snapshot_id
    steps = {
        item.node_key.rsplit(":", 1)[-1]: item
        for item in store.list_steps(organization_id, rerun_id)
    }
    assert steps["entities"].state == "SUCCEEDED"
    assert steps["semantics"].state == "DISPATCHED"


def test_refresh_reruns_m05_and_keeps_m02_m04(workflow_composition, manifest_event) -> None:
    organization_id = manifest_event.organization_id
    run_id = workflow_composition.consume_manifest(manifest_event).processing_run_id
    _complete_m05(workflow_composition, organization_id, run_id)
    gate = _gate(workflow_composition, manifest_event)
    store = workflow_composition.store
    original = {
        item.node_key.rsplit(":", 1)[-1]: item for item in store.list_steps(organization_id, run_id)
    }

    outcome = gate(organization_id, (run_id,), refresh_entity_resolution=True)

    ((_, refreshed_id),) = outcome.extended
    steps = {
        item.node_key.rsplit(":", 1)[-1]: item
        for item in store.list_steps(organization_id, refreshed_id)
    }
    for suffix in ("read", "normalize"):
        assert steps[suffix].state == "SUCCEEDED"
        assert steps[suffix].semantic_effect_key == original[suffix].semantic_effect_key
    assert steps["entities"].state == "DISPATCHED"
    assert steps["entities"].semantic_effect_key != original["entities"].semantic_effect_key
    # M06 waits behind its own manual gate until M05 has finished again.
    assert steps["semantics"].state == "PENDING"
    command = ProcessingStepCommandV1.model_validate_json(
        store.list_deliveries(organization_id, refreshed_id)[-1].payload
    )
    assert command.target_module == "L2-M05"


def test_refresh_is_refused_while_the_run_is_still_running(
    workflow_composition, manifest_event
) -> None:
    organization_id = manifest_event.organization_id
    run_id = workflow_composition.consume_manifest(manifest_event).processing_run_id

    with pytest.raises(WorkflowError) as refused:
        _gate(workflow_composition, manifest_event)(
            organization_id, (run_id,), refresh_entity_resolution=True
        )

    assert refused.value.code == "L2-M05-REFRESH-REQUIRES-FINISHED-RUN"
