# ruff: noqa: ANN001, F811
"""The manual run-level M08 gate: extends finished M01-M07 runs, bounded input."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import UUID

import pytest

from data_platform.layer2_processing.m01_processing_workflow.application import (
    StartChunkingEmbedding,
    StartQualityReview,
)
from data_platform.layer2_processing.m01_processing_workflow.application.propagation import (
    terminalize_run_if_complete,
)
from data_platform.layer2_processing.m01_processing_workflow.composition import Uuid7Generator
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    QUALITY_NODE_KEY,
    RUN_OUTPUT_SET_KIND,
    WorkflowPolicy,
    build_snapshot,
    run_output_set,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)

from .test_chunking_embedding_gate import (  # noqa: F401 - fixture re-export
    M07_POLICY,
    _artifact,
    _Clock,
    _finish,
    _workflow,
    mixed_event,
)

M08_POLICY = WorkflowPolicy(
    "thesis-m01-m08-v1",
    "1.0",
    "8" * 64,
    timedelta(hours=12),
    timedelta(minutes=15),
    3,
    7000,
    enable_m05=True,
    enable_m06=True,
    enable_m07=True,
    enable_m08=True,
    semantic_dependency_profile="M04_AND_M05",
    m07_input_profile="SEMANTIC_TEXT",
    completion_mode="FINAL_PUBLISH",
    m06_activation="MANUAL",
    m07_activation="MANUAL",
    m07_asset_scope="DOCUMENTS_ONLY",
    m08_activation="MANUAL",
)


def _gate(workflow, event) -> StartQualityReview:
    return StartQualityReview(
        workflow.uow_factory,
        workflow.dispatch_ready_steps,
        _Clock(event.occurred_at + timedelta(days=1)),
        Uuid7Generator(),
        M08_POLICY,
    )


def test_manual_m08_policy_requires_m08() -> None:
    with pytest.raises(ValueError, match="manual M08"):
        replace(M08_POLICY, enable_m08=False, completion_mode="INTERMEDIATE_ONLY")


def test_every_run_gets_one_manual_quality_node_records_included(mixed_event) -> None:
    snapshot = build_snapshot(
        snapshot_id=UUID(int=8),
        assets=mixed_event.payload.published_assets,
        read_reference=mixed_event.payload.read_reference,
        policy=M08_POLICY,
        started_at=mixed_event.occurred_at,
    )
    quality = [node for node in snapshot.nodes if node.target_module == "L2-M08"]
    assert [(node.node_key, node.activation_mode) for node in quality] == [
        (QUALITY_NODE_KEY, "MANUAL")
    ]
    assert snapshot.completion_mode == "FINAL_PUBLISH"
    # A record-only cohort (Mongo) is judged too: M08 waits for its M05/M06
    # steps; M07 stays documents-only (DISABLED for records).
    records_only = build_snapshot(
        snapshot_id=UUID(int=9),
        assets=mixed_event.payload.published_assets[:1],
        read_reference=mixed_event.payload.read_reference,
        policy=M08_POLICY,
        started_at=mixed_event.occurred_at,
    )
    assert records_only.completion_mode == "FINAL_PUBLISH"
    nodes = {node.node_key: node for node in records_only.nodes}
    assert nodes[QUALITY_NODE_KEY].activation_mode == "MANUAL"
    gated_by = {e.predecessor for e in records_only.edges if e.successor == QUALITY_NODE_KEY}
    assert {nodes[key].target_module for key in gated_by} == {"L2-M05", "L2-M06"}
    assert all(
        node.activation_mode == "DISABLED"
        for node in records_only.nodes
        if node.target_module == "L2-M07"
    )


def test_finished_m07_run_is_extended_and_m08_gets_one_exact_output_set(mixed_event) -> None:
    organization_id = mixed_event.organization_id
    workflow = _workflow(mixed_event, M07_POLICY)
    run_id = workflow.consume_manifest(mixed_event).processing_run_id
    _finish(
        workflow,
        organization_id,
        run_id,
        through={"read", "normalize", "entities", "semantics", "embedding"},
    )
    store = workflow.store

    outcome = _gate(workflow, mixed_event)(organization_id, (run_id,))

    ((old, new),) = outcome.extended
    assert old == run_id and outcome.dispatched_steps == 1
    run = store.get_run(organization_id, new)
    snapshot = store.get_snapshot(organization_id, run.snapshot_id)
    assert snapshot.policy_id == "thesis-m01-m08-v1"
    assert snapshot.completion_mode == "FINAL_PUBLISH"
    steps = {item.node_key: item for item in store.list_steps(organization_id, new)}
    assert steps[QUALITY_NODE_KEY].state == "DISPATCHED"
    command = ProcessingStepCommandV1.model_validate_json(
        store.list_deliveries(organization_id, new)[-1].payload
    )
    assert command.target_module == "L2-M08" and command.operation == "VALIDATE_QUALITY"
    (reference,) = command.input_artifacts
    predecessors = [e.predecessor for e in snapshot.edges if e.successor == QUALITY_NODE_KEY]
    expected_id, expected_checksum = run_output_set(
        [
            (key, a.artifact_kind, str(a.artifact_id), a.artifact_version, a.checksum_sha256)
            for key in predecessors
            for a in steps[key].output_artifacts
        ]
    )
    assert reference.artifact_kind == RUN_OUTPUT_SET_KIND
    assert (reference.artifact_id, reference.checksum_sha256) == (expected_id, expected_checksum)
    # A second click re-uses the open extension.
    assert _gate(workflow, mixed_event)(organization_id, (run_id,)).run_ids == (new,)

    # The run completes (FINAL_PUBLISH) only once M08 returns a FINAL_MANIFEST.
    quality = steps[QUALITY_NODE_KEY]
    others = tuple(item for key, item in steps.items() if key != QUALITY_NODE_KEY)
    without_manifest = replace(quality, state="SUCCEEDED", output_artifacts=())
    assert (
        terminalize_run_if_complete(store, run, (*others, without_manifest), snapshot).state
        == "RUNNING"
    )
    published = replace(
        quality, state="SUCCEEDED", output_artifacts=(_artifact(9, "FINAL_MANIFEST"),)
    )
    assert (
        terminalize_run_if_complete(store, run, (*others, published), snapshot).state == "SUCCEEDED"
    )


def test_m08_refuses_before_m07_is_complete(mixed_event) -> None:
    organization_id = mixed_event.organization_id
    workflow = _workflow(mixed_event, M07_POLICY)
    run_id = workflow.consume_manifest(mixed_event).processing_run_id
    _finish(
        workflow, organization_id, run_id, through={"read", "normalize", "entities", "semantics"}
    )
    steps = workflow.store.list_steps(organization_id, run_id)
    pdf = next(step for step in steps if step.node_key == "asset-note-0030:embedding")
    workflow.store.steps[(organization_id, pdf.step_run_id)] = replace(pdf, state="FAILED")

    with pytest.raises(WorkflowError) as blocked:
        _gate(workflow, mixed_event)(organization_id, (run_id,))

    assert blocked.value.code == "L2-M08-UPSTREAM-INCOMPLETE"


def test_rerunning_m07_invalidates_the_quality_step(mixed_event) -> None:
    organization_id = mixed_event.organization_id
    workflow = _workflow(mixed_event, M07_POLICY)
    run_id = workflow.consume_manifest(mixed_event).processing_run_id
    _finish(
        workflow,
        organization_id,
        run_id,
        through={"read", "normalize", "entities", "semantics", "embedding"},
    )
    ((_, quality_run),) = _gate(workflow, mixed_event)(organization_id, (run_id,)).extended
    store = workflow.store
    for step in store.list_steps(organization_id, quality_run):
        if step.node_key == QUALITY_NODE_KEY:
            store.steps[(organization_id, step.step_run_id)] = replace(
                step, state="SUCCEEDED", output_artifacts=(_artifact(7, "FINAL_MANIFEST"),)
            )
            store.link_effect(organization_id, step.semantic_effect_key, "f" * 64)
    run = store.get_run(organization_id, quality_run)
    store.runs[(organization_id, quality_run)] = replace(run, state="SUCCEEDED")
    rerun = StartChunkingEmbedding(
        workflow.uow_factory,
        workflow.dispatch_ready_steps,
        _Clock(mixed_event.occurred_at + timedelta(days=2)),
        Uuid7Generator(),
        M08_POLICY,
    )

    ((_, chunk_run),) = rerun(organization_id, (quality_run,)).extended

    steps = {item.node_key: item for item in store.list_steps(organization_id, chunk_run)}
    assert steps["asset-note-0030:embedding"].state == "DISPATCHED"
    assert steps[QUALITY_NODE_KEY].state == "PENDING"  # waits for its own gate again
