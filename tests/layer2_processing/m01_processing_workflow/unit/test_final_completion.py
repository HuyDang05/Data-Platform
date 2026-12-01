from dataclasses import replace
from datetime import timedelta
from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.application.propagation import (
    terminalize_run_if_complete,
)
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    ProcessingRun,
    StepRun,
    WorkflowPolicy,
    build_snapshot,
)


class _Store:
    def __init__(self) -> None:
        self.saved: ProcessingRun | None = None

    def save_run(self, run: ProcessingRun, *, expected_revision: int) -> None:
        assert run.revision == expected_revision + 1
        self.saved = run


def test_final_publish_does_not_succeed_without_exact_manifest(manifest_event: object) -> None:
    event = manifest_event
    policy = WorkflowPolicy(
        "full-v2",
        "2.0",
        "f" * 64,
        timedelta(hours=1),
        timedelta(minutes=5),
        3,
        100,
        enable_m05=True,
        enable_m06=True,
        enable_m07=True,
        enable_m08=True,
        m07_input_profile="SEMANTIC_TEXT",
        completion_mode="FINAL_PUBLISH",
    )
    snapshot = build_snapshot(
        snapshot_id=UUID(int=100),
        assets=event.payload.published_assets,  # type: ignore[attr-defined]
        read_reference=event.payload.read_reference,  # type: ignore[attr-defined]
        policy=policy,
        started_at=event.occurred_at,  # type: ignore[attr-defined]
    )
    run = ProcessingRun(
        UUID(int=101),
        event.organization_id,  # type: ignore[attr-defined]
        "a" * 64,
        snapshot.snapshot_id,
        snapshot.checksum,
        "RUNNING",
        1,
        UUID(int=101),
        None,
        snapshot.deadline_at,
    )
    steps = tuple(
        StepRun(UUID(int=index + 1), run.run_id, node.node_key, state="SUCCEEDED")
        for index, node in enumerate(snapshot.nodes)
    )
    store = _Store()

    assert terminalize_run_if_complete(store, run, steps, snapshot) == run
    assert store.saved is None

    final = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=200),
        artifact_kind="FINAL_MANIFEST",
        artifact_version=1,
        checksum_sha256="b" * 64,
    )
    completed_steps = tuple(
        replace(step, output_artifacts=(final,)) if step.node_key == "run:quality" else step
        for step in steps
    )
    completed = terminalize_run_if_complete(store, run, completed_steps, snapshot)

    assert completed.state == "SUCCEEDED"
    assert store.saved == completed


def test_content_quarantine_keeps_successful_asset_branches(manifest_event: object) -> None:
    event = manifest_event
    first = event.payload.published_assets[0]  # type: ignore[attr-defined]
    second = first.model_copy(update={"asset_id": f"{first.asset_id}-scan"})
    policy = WorkflowPolicy(
        "partial-v1",
        "1.0",
        "a" * 64,
        timedelta(hours=1),
        timedelta(minutes=30),
        3,
        100,
        enable_m05=True,
    )
    snapshot = build_snapshot(
        snapshot_id=UUID(int=300),
        assets=(first, second),
        read_reference=event.payload.read_reference,  # type: ignore[attr-defined]
        policy=policy,
        started_at=event.occurred_at,  # type: ignore[attr-defined]
    )
    run = ProcessingRun(
        UUID(int=301),
        event.organization_id,  # type: ignore[attr-defined]
        "b" * 64,
        snapshot.snapshot_id,
        snapshot.checksum,
        "RUNNING",
        1,
        UUID(int=301),
        None,
        snapshot.deadline_at,
    )
    steps = tuple(
        StepRun(
            UUID(int=index + 400),
            run.run_id,
            node.node_key,
            state=(
                "SUCCEEDED"
                if node.asset_id == first.asset_id and node.activation_mode != "DISABLED"
                else "SKIPPED"
                if node.activation_mode == "DISABLED"
                else "QUARANTINED"
                if node.node_key.endswith(":read")
                else "BLOCKED"
            ),
        )
        for index, node in enumerate(snapshot.nodes)
    )

    completed = terminalize_run_if_complete(_Store(), run, steps, snapshot)

    assert completed.state == "SUCCEEDED"
