"""Helpers shared by the step executors."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import cast
from uuid import NAMESPACE_URL, UUID, uuid5

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CheckpointReferenceV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import ModuleId


def stable_uuid(domain: str, value: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"data-platform:{domain}:{value}")


def success_status(
    command: ProcessingStepCommandV1,
    *,
    producer_module: str,
    checkpoint_id: UUID,
    checkpoint_checksum: str,
    artifact_id: UUID,
    artifact_kind: str,
    artifact_checksum: str,
) -> ProcessingStepStatusV1:
    effect_receipt = hashlib.sha256(
        f"{command.semantic_effect_key}:{artifact_checksum}".encode()
    ).hexdigest()
    return ProcessingStepStatusV1.model_validate(
        {
            "status_id": stable_uuid("status", f"{command.command_id}:{artifact_checksum}"),
            "command_id": command.command_id,
            "organization_id": command.context.organization_id,
            "run_id": command.context.run_id,
            "step_run_id": command.context.step_run_id,
            "producer_module": producer_module,
            "state": "SUCCEEDED",
            "attempt": command.attempt,
            "fencing_token": command.fencing_token,
            "retryable": False,
            "reason_code": None,
            "checkpoint": CheckpointReferenceV1(
                checkpoint_reference_id=checkpoint_id,
                owner_module=cast(ModuleId, producer_module),
                checkpoint_version="1.0",
                checkpoint_id=str(checkpoint_id),
                checksum_sha256=checkpoint_checksum,
            ),
            "output_artifacts": (
                {
                    "artifact_id": artifact_id,
                    "artifact_kind": artifact_kind,
                    "artifact_version": 1,
                    "checksum_sha256": artifact_checksum,
                },
            ),
            "evidence": (),
            "effect_receipt_id": effect_receipt,
            "occurred_at": datetime.now(UTC),
            "correlation": command.context.correlation,
        }
    )
