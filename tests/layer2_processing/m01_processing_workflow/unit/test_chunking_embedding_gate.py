# ruff: noqa: ANN001
"""The manual M07 gate: documents only, extends completed M01-M06 runs."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import pytest

from data_platform.layer1_integration.contracts.v1 import EventEnvelopeV1
from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.application import (
    StartChunkingEmbedding,
    StartSemanticEnrichment,
)
from data_platform.layer2_processing.m01_processing_workflow.composition import (
    ProcessingWorkflowComposition,
    ProcessingWorkflowGate,
    Uuid7Generator,
    build_processing_workflow_composition,
)
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    WorkflowPolicy,
    build_snapshot,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)

M06_POLICY = WorkflowPolicy(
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
M07_POLICY = WorkflowPolicy(
    "thesis-m01-m07-v1",
    "1.0",
    "7" * 64,
    timedelta(hours=12),
    timedelta(minutes=15),
    3,
    7000,
    enable_m05=True,
    enable_m06=True,
    enable_m07=True,
    semantic_dependency_profile="M04_AND_M05",
    m07_input_profile="SEMANTIC_TEXT",
    m06_activation="MANUAL",
    m07_activation="MANUAL",
    m07_asset_scope="DOCUMENTS_ONLY",
)
KINDS = {
    "read": "EXTRACTION_BATCH",
    "normalize": "NORMALIZATION_BATCH",
    "entities": "ENTITY_RESOLUTION_BATCH",
    "semantics": "SEMANTIC_BATCH",
    "embedding": "CHUNK_SET",
}


class _Clock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


@pytest.fixture
def mixed_event() -> EventEnvelopeV1:
    document = json.loads(
        Path(
            "specs/l1-m03-validation-discovery/contracts/examples/event-envelope-v1.json"
        ).read_text(encoding="utf-8")
    )
    payload = next(
        item
        for item in document["events"]
        if item["event_type"] == "layer1.source-manifest.published.v1"
    )
    record_asset = payload["payload"]["published_assets"][0]
    pdf_asset = {
        **record_asset,
        "asset_id": "asset-note-0030",
        "provider_asset_id": "notes/QH-DOC-0030_size_exchange.pdf",
        "data_kind": "FILE_BYTES",
        "mime_type": "application/pdf",
        "size": 2048,
        "checksum": "c" * 64,
        "etag": "etag-1",
    }
    payload["payload"]["published_assets"] = [record_asset, pdf_asset]
    return EventEnvelopeV1.model_validate(payload)


def _workflow(event: EventEnvelopeV1, policy: WorkflowPolicy) -> ProcessingWorkflowComposition:
    class _Frozen:
        def now(self) -> datetime:
            return event.occurred_at

    return build_processing_workflow_composition(
        ProcessingWorkflowGate(True, True, True),
        clock=_Frozen(),
        policy=policy,
        semantic_policy=policy,
        embedding_policy=policy if policy.enable_m07 else None,
    )


def _artifact(identifier: int, kind: str) -> ImmutableArtifactReferenceV1:
    return ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=identifier),
        artifact_kind=kind,
        artifact_version=1,
        checksum_sha256=f"{identifier:x}".rjust(64, "0"),
    )


def _finish(workflow, organization_id: str, run_id: UUID, *, through: set[str]) -> None:
    store = workflow.store
    for index, step in enumerate(store.list_steps(organization_id, run_id), start=1):
        suffix = step.node_key.rsplit(":", 1)[-1]
        key = (organization_id, step.step_run_id)
        if suffix in through and step.state != "SKIPPED":
            store.steps[key] = replace(
                step,
                state="SUCCEEDED",
                revision=step.revision + 1,
                output_artifacts=(_artifact(100 + index, KINDS[suffix]),),
            )
            store.link_effect(
                organization_id,
                step.semantic_effect_key,
                sha256(step.semantic_effect_key.encode()).hexdigest(),
            )
        elif suffix not in through:
            store.steps[key] = replace(step, state="SKIPPED", revision=step.revision + 1)
    run = store.get_run(organization_id, run_id)
    store.runs[(organization_id, run_id)] = replace(
        run, state="SUCCEEDED", revision=run.revision + 1
    )


def _gate(workflow, event) -> StartChunkingEmbedding:
    return StartChunkingEmbedding(
        workflow.uow_factory,
        workflow.dispatch_ready_steps,
        _Clock(event.occurred_at + timedelta(days=1)),
        Uuid7Generator(),
        M07_POLICY,
    )


def test_new_m07_snapshot_embeds_documents_only_behind_a_manual_gate(mixed_event) -> None:
    snapshot = build_snapshot(
        snapshot_id=UUID(int=5),
        assets=mixed_event.payload.published_assets,
        read_reference=mixed_event.payload.read_reference,
        policy=M07_POLICY,
        started_at=mixed_event.occurred_at,
    )
    nodes = {node.node_key: node for node in snapshot.nodes}

    pdf = nodes["asset-note-0030:embedding"]
    assert pdf.activation_mode == "MANUAL" and pdf.input_profile == "SEMANTIC_TEXT"
    assert nodes["asset-orders:embedding"].activation_mode == "DISABLED"
    predecessors = {edge.predecessor for edge in snapshot.edges if edge.successor == pdf.node_key}
    assert predecessors == {"asset-note-0030:normalize", "asset-note-0030:semantics"}


def test_a_finished_m06_run_is_extended_and_only_documents_are_dispatched(mixed_event) -> None:
    organization_id = mixed_event.organization_id
    workflow = _workflow(mixed_event, M06_POLICY)
    run_id = workflow.consume_manifest(mixed_event).processing_run_id
    _finish(
        workflow, organization_id, run_id, through={"read", "normalize", "entities", "semantics"}
    )
    store = workflow.store
    original = {item.node_key: item for item in store.list_steps(organization_id, run_id)}

    outcome = _gate(workflow, mixed_event)(organization_id, (run_id,))

    ((old, new),) = outcome.extended
    assert old == run_id and outcome.dispatched_steps == 1
    extended = store.get_run(organization_id, new)
    snapshot = store.get_snapshot(organization_id, extended.snapshot_id)
    assert snapshot.policy_id == "thesis-m01-m07-v1"
    steps = {item.node_key: item for item in store.list_steps(organization_id, new)}
    for key, step in original.items():
        if key.endswith((":read", ":normalize", ":entities", ":semantics")):
            assert steps[key].state == "SUCCEEDED"
            assert steps[key].semantic_effect_key == step.semantic_effect_key
    assert steps["asset-note-0030:embedding"].state == "DISPATCHED"
    assert steps["asset-orders:embedding"].state in {"PENDING", "SKIPPED"}
    command = ProcessingStepCommandV1.model_validate_json(
        store.list_deliveries(organization_id, new)[-1].payload
    )
    assert command.target_module == "L2-M07"
    assert {item.artifact_kind for item in command.input_artifacts} == {
        "NORMALIZATION_BATCH",
        "SEMANTIC_BATCH",
    }
    # A second click re-uses the extension.
    assert _gate(workflow, mixed_event)(organization_id, (run_id,)).run_ids == (new,)


def test_m07_refuses_before_m06_is_complete(mixed_event) -> None:
    organization_id = mixed_event.organization_id
    workflow = _workflow(mixed_event, M06_POLICY)
    run_id = workflow.consume_manifest(mixed_event).processing_run_id
    _finish(workflow, organization_id, run_id, through={"read", "normalize", "entities"})

    with pytest.raises(WorkflowError) as blocked:
        _gate(workflow, mixed_event)(organization_id, (run_id,))

    assert blocked.value.code == "L2-M07-SEMANTICS-INCOMPLETE"


def test_rerunning_m06_invalidates_manual_m07_steps(mixed_event) -> None:
    organization_id = mixed_event.organization_id
    workflow = _workflow(mixed_event, M07_POLICY)
    run_id = workflow.consume_manifest(mixed_event).processing_run_id
    _finish(
        workflow,
        organization_id,
        run_id,
        through={"read", "normalize", "entities", "semantics", "embedding"},
    )
    gate = StartSemanticEnrichment(
        workflow.uow_factory,
        workflow.dispatch_ready_steps,
        _Clock(mixed_event.occurred_at + timedelta(days=1)),
        Uuid7Generator(),
        M07_POLICY,
    )

    ((_, rerun_id),) = gate(organization_id, (run_id,)).extended

    steps = {item.node_key: item for item in workflow.store.list_steps(organization_id, rerun_id)}
    assert steps["asset-note-0030:semantics"].state == "DISPATCHED"
    # Stale chunks are not kept: M07 waits for its own gate again.
    assert steps["asset-note-0030:embedding"].state == "PENDING"
