"""Reference-only structured-processing completed event. FAIL must not emit this event."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode

COMPLETED_EVENT_TYPE = "layer2.structured_processing.completed"
_READY = frozenset({"PASS", "PASS_WITH_WARNINGS"})


def build_completed_event(
    *,
    tenant_id: str,
    run_id: UUID,
    step_id: UUID,
    asset_id: UUID,
    asset_version: int,
    processing_plan_id: UUID,
    processing_plan_version: int,
    structured_manifest_ref: str,
    normalized_artifact_ref: str,
    quality_report_ref: str,
    dataset_disposition: str,
    manifest_checksum: str,
    normalized_checksum: str | None,
    occurred_at: datetime,
    correlation_id: UUID,
) -> dict[str, object]:
    if dataset_disposition not in _READY:
        raise Layer2Error(
            Layer2ErrorCode.L2_QUALITY_GATE_FAILED,
            "Completed event is not emitted when the dataset fails quality",
        )
    return {
        "event_id": str(uuid4()),
        "event_type": COMPLETED_EVENT_TYPE,
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "tenant_id": tenant_id,
        "run_id": str(run_id),
        "step_id": str(step_id),
        "asset_id": str(asset_id),
        "asset_version": asset_version,
        "processing_plan_id": str(processing_plan_id),
        "processing_plan_version": processing_plan_version,
        "structured_manifest_ref": structured_manifest_ref,
        "normalized_artifact_ref": normalized_artifact_ref,
        "quality_report_ref": quality_report_ref,
        "dataset_disposition": dataset_disposition,
        "manifest_checksum": manifest_checksum,
        "normalized_checksum": normalized_checksum,
        "occurred_at": occurred_at.isoformat(),
        "correlation_id": str(correlation_id),
    }
