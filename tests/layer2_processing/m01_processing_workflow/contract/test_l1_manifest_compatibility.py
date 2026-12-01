# ruff: noqa: ANN001

from datetime import timedelta
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CorrelationV1,
    ProcessingStepCommandV1,
    SourceHandoffV1,
    WorkflowContextV1,
)


def test_canonical_l1_fixture_builds_m02_command(manifest_event) -> None:
    payload = manifest_event.payload
    asset = payload.published_assets[0]
    command = ProcessingStepCommandV1(
        command_id=UUID(int=101),
        target_module="L2-M02",
        operation="INGEST_RECORDS",
        context=WorkflowContextV1(
            organization_id=manifest_event.organization_id,
            run_id=UUID(int=1),
            step_run_id=UUID(int=2),
            snapshot_id=UUID(int=3),
            snapshot_checksum="a" * 64,
            policy_id="default",
            policy_version="1.0",
            deadline_at=manifest_event.occurred_at + timedelta(hours=1),
            correlation=CorrelationV1(
                correlation_id=manifest_event.correlation_id,
                causation_id=manifest_event.event_id,
            ),
        ),
        attempt=1,
        max_attempts=3,
        fencing_token=1,
        lease_expires_at=manifest_event.occurred_at + timedelta(minutes=5),
        idempotency_key="b" * 64,
        semantic_effect_key="c" * 64,
        source_handoff=SourceHandoffV1(
            read_reference=payload.read_reference,
            published_asset=asset,
        ),
        input_artifacts=(),
        checkpoint=None,
    )
    assert command.source_handoff.published_asset is asset
