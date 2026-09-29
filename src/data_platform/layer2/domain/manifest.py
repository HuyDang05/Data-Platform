"""StructuredProcessingManifestV1 builder. Checksum covers the summary body, not raw rows."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from hashlib import sha256
from json import dumps
from uuid import UUID

from data_platform.shared.kernel.mapping import as_int


def build_structured_manifest(
    *,
    tenant_id: str,
    run: Mapping[str, object],
    step_id: UUID,
    extraction_profile_id: str,
    extraction_profile_version: str,
    normalization_ruleset_id: str,
    normalization_ruleset_version: str,
    quality_policy_id: str,
    quality_policy_version: str,
    batch_count: int,
    source_record_count: int,
    accepted_count: int,
    warning_count: int,
    quarantined_count: int,
    duplicate_count: int,
    extracted_artifact_refs: Sequence[str],
    normalized_artifact_ref: str,
    quarantine_artifact_ref: str,
    quality_report_ref: str,
    total_bytes: int,
    started_at: datetime,
    finished_at: datetime,
    dataset_disposition: str,
    source_snapshot_marker: str | None,
    consistency_level: str,
    limitations: Sequence[str] = (),
) -> dict[str, object]:
    body: dict[str, object] = {
        "schema_version": "1.0",
        "tenant_id": tenant_id,
        "run_id": str(run["run_id"]),
        "step_id": str(step_id),
        "processing_plan_id": str(run["processing_plan_id"]),
        "processing_plan_version": as_int(run["processing_plan_version"]),
        "plan_fingerprint": str(run["plan_fingerprint"]),
        "asset_id": str(run["asset_id"]),
        "asset_version": as_int(run["asset_version"]),
        "source_id": str(run["source_id"]),
        "source_type": "POSTGRESQL",
        "source_snapshot_marker": source_snapshot_marker,
        "consistency_level": consistency_level,
        "extraction_profile_id": extraction_profile_id,
        "extraction_profile_version": extraction_profile_version,
        "normalization_ruleset_id": normalization_ruleset_id,
        "normalization_ruleset_version": normalization_ruleset_version,
        "quality_policy_id": quality_policy_id,
        "quality_policy_version": quality_policy_version,
        "batch_count": batch_count,
        "source_record_count": source_record_count,
        "accepted_count": accepted_count,
        "warning_count": warning_count,
        "quarantined_count": quarantined_count,
        "duplicate_count": duplicate_count,
        "extracted_artifact_refs": list(extracted_artifact_refs),
        "normalized_artifact_ref": normalized_artifact_ref,
        "quarantine_artifact_ref": quarantine_artifact_ref,
        "quality_report_ref": quality_report_ref,
        "manifest_checksum": "",
        "total_bytes": total_bytes,
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "correlation_id": str(run["correlation_id"]),
        "dataset_disposition": dataset_disposition,
        "limitations": list(limitations),
    }
    digest = sha256(
        dumps(
            {key: value for key, value in body.items() if key != "manifest_checksum"},
            sort_keys=True,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    body["manifest_checksum"] = digest
    return body
