# ruff: noqa: ANN001

from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    WorkflowPolicy,
    build_snapshot,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CorrelationV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)


def test_cp_l2_01_mongodb_route_and_duplicate_intake(workflow_composition, manifest_event) -> None:
    first = workflow_composition.consume_manifest(manifest_event)
    second = workflow_composition.consume_manifest(manifest_event)
    assert first.processing_run_id == second.processing_run_id
    run = workflow_composition.store.get_run(
        manifest_event.organization_id, first.processing_run_id
    )
    snapshot = workflow_composition.store.get_snapshot(
        manifest_event.organization_id, run.snapshot_id
    )
    assert snapshot.checksum == run.snapshot_checksum
    assert {node.target_module for node in snapshot.nodes} >= {"L2-M02", "L2-M04"}
    assert all(node.target_module != "L2-M08" for node in snapshot.nodes)
    assert "L2-M03" not in {node.target_module for node in snapshot.nodes}


def test_cp_l2_01_drive_route(manifest_event) -> None:
    asset = manifest_event.payload.published_assets[0].model_copy(
        update={
            "asset_id": "drive-pdf",
            "provider_asset_id": "pdf-001",
            "data_kind": "FILE_BYTES",
            "mime_type": "application/pdf",
        }
    )
    policy = WorkflowPolicy(
        "default",
        "1.0",
        "a" * 64,
        __import__("datetime").timedelta(hours=1),
        __import__("datetime").timedelta(minutes=5),
        3,
        100,
    )
    snapshot = build_snapshot(
        snapshot_id=UUID(int=4),
        assets=(asset,),
        read_reference=manifest_event.payload.read_reference,
        policy=policy,
        started_at=manifest_event.occurred_at,
    )
    modules = {node.target_module for node in snapshot.nodes}
    assert "L2-M03" in modules and "L2-M02" not in modules


def test_cp_l2_01_dispatches_m02_then_m04(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    assert (
        workflow_composition.dispatch_ready_steps(
            manifest_event.organization_id, receipt.processing_run_id
        )
        == 1
    )
    first = workflow_composition.store.list_deliveries(
        manifest_event.organization_id, receipt.processing_run_id
    )[0]
    command = ProcessingStepCommandV1.model_validate_json(first.payload)
    assert command.target_module == "L2-M02"
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=700),
        artifact_kind="STRUCTURED_RECORDS",
        artifact_version=1,
        checksum_sha256="d" * 64,
    )
    status = ProcessingStepStatusV1(
        status_id=UUID(int=701),
        command_id=command.command_id,
        organization_id=manifest_event.organization_id,
        run_id=command.context.run_id,
        step_run_id=command.context.step_run_id,
        producer_module="L2-M02",
        state="SUCCEEDED",
        attempt=command.attempt,
        fencing_token=command.fencing_token,
        retryable=False,
        reason_code=None,
        checkpoint=None,
        output_artifacts=(artifact,),
        evidence=(),
        effect_receipt_id="e" * 64,
        occurred_at=manifest_event.occurred_at,
        correlation=CorrelationV1(
            correlation_id=manifest_event.correlation_id,
            causation_id=command.command_id,
        ),
    )
    assert workflow_composition.apply_step_status(status)
    assert (
        workflow_composition.dispatch_ready_steps(
            manifest_event.organization_id, receipt.processing_run_id
        )
        == 1
    )
    deliveries = workflow_composition.store.list_deliveries(
        manifest_event.organization_id, receipt.processing_run_id
    )
    second = ProcessingStepCommandV1.model_validate_json(deliveries[-1].payload)
    assert second.target_module == "L2-M04"
    assert second.input_artifacts == (artifact,)
