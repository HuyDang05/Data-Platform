"""Assemble additive F009 GET-status fields from operational rows (no raw payloads)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from data_platform.shared.kernel.mapping import as_int


def project_run_status(
    run: Mapping[str, object],
    *,
    step: Mapping[str, object] | None,
    checkpoint: Mapping[str, object] | None,
    quality: Mapping[str, object] | None,
    artifacts: Sequence[Mapping[str, object]],
) -> dict[str, Any]:
    projected: dict[str, Any] = dict(run)
    if step is not None:
        projected["current_step_key"] = step.get("step_key")
        projected["step_status"] = step.get("status")
        projected["attempt_count"] = as_int(step.get("attempt_count"), default=0)
    if checkpoint is not None:
        projected["committed_batch_count"] = as_int(
            checkpoint.get("last_batch_sequence"), default=0
        )
        projected["extracted_record_count"] = as_int(checkpoint.get("record_count"), default=0)
        projected["last_checkpoint_at"] = checkpoint.get("updated_at")
    if quality is not None:
        projected["accepted_count"] = as_int(quality["accepted_count"])
        projected["warning_count"] = as_int(quality["warning_count"])
        projected["quarantined_count"] = as_int(quality["quarantined_count"])
        projected["dataset_disposition"] = quality["dataset_disposition"]
    by_kind = {str(item["kind"]): item for item in artifacts}
    normalized = by_kind.get("NORMALIZED_DATASET")
    if normalized is not None:
        projected["normalized_artifact_ref"] = str(normalized["uri"])
    quality_artifact = by_kind.get("QUALITY_REPORT")
    if quality_artifact is not None:
        projected["quality_report_ref"] = str(quality_artifact["uri"])
    error_code = run.get("error_code")
    if error_code:
        projected["last_redacted_error"] = str(error_code)
    return projected


def quality_report_uri(artifacts: Sequence[Mapping[str, object]]) -> str | None:
    for item in artifacts:
        if str(item.get("kind")) == "QUALITY_REPORT":
            return str(item["uri"])
    return None


def step_id_of(step: Mapping[str, object] | None) -> UUID | None:
    if step is None or step.get("step_id") is None:
        return None
    return UUID(str(step["step_id"]))
