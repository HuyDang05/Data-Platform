"""Deterministic identities for intake, commands and external effects."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import NewType
from uuid import UUID

RunId = NewType("RunId", UUID)
StepRunId = NewType("StepRunId", UUID)
SnapshotId = NewType("SnapshotId", UUID)


def _digest(parts: tuple[object, ...]) -> str:
    material = json.dumps(parts, separators=(",", ":"), ensure_ascii=True, default=str)
    return sha256(material.encode("utf-8")).hexdigest()


def semantic_intake_key(
    *,
    contract_major: int,
    organization_id: str,
    source_id: UUID,
    config_version_id: UUID,
    manifest_id: UUID,
    manifest_version: int,
) -> str:
    return _digest(
        (
            "l2-m01-intake-v1",
            contract_major,
            organization_id,
            source_id,
            config_version_id,
            manifest_id,
            manifest_version,
        )
    )


def semantic_effect_key(
    *,
    semantic_key: str,
    snapshot_checksum: str,
    node_key: str,
    execution_id: UUID | None = None,
) -> str:
    if execution_id is None:
        return _digest(("l2-m01-effect-v1", semantic_key, snapshot_checksum, node_key))
    return _digest(
        ("l2-m01-effect-v1", semantic_key, snapshot_checksum, node_key, execution_id)
    )


def command_idempotency_key(*, step_run_id: UUID, attempt: int, effect_key: str) -> str:
    return _digest(("l2-m01-command-v1", step_run_id, attempt, effect_key))


__all__ = [
    "RunId",
    "SnapshotId",
    "StepRunId",
    "command_idempotency_key",
    "semantic_effect_key",
    "semantic_intake_key",
]
