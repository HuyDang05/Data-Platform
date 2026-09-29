"""Committed batch checkpoint rules. Source databases are never used as checkpoints."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.extraction_profile import ExtractionProfile
from data_platform.shared.kernel.mapping import as_int


@dataclass(frozen=True, slots=True)
class BatchCheckpoint:
    last_batch_sequence: int
    cursor_value: str
    profile_version: str
    source_snapshot_marker: str | None
    record_count: int
    byte_count: int
    artifact_ref: str | None = None
    artifact_checksum: str | None = None


def checkpoint_from_mapping(row: Mapping[str, object] | None) -> BatchCheckpoint | None:
    if row is None:
        return None
    return BatchCheckpoint(
        last_batch_sequence=as_int(row["last_batch_sequence"]),
        cursor_value=str(row["cursor_value"]),
        profile_version=str(row["profile_version"]),
        source_snapshot_marker=(
            None
            if row.get("source_snapshot_marker") is None
            else str(row["source_snapshot_marker"])
        ),
        record_count=as_int(row["record_count"]),
        byte_count=as_int(row["byte_count"]),
        artifact_ref=None if row.get("artifact_ref") is None else str(row["artifact_ref"]),
        artifact_checksum=(
            None if row.get("artifact_checksum") is None else str(row["artifact_checksum"])
        ),
    )


def resume_cursor(checkpoint: BatchCheckpoint | None) -> str | None:
    if checkpoint is None or checkpoint.last_batch_sequence <= 0:
        return None
    return checkpoint.cursor_value


def next_batch_sequence(checkpoint: BatchCheckpoint | None) -> int:
    if checkpoint is None:
        return 1
    return checkpoint.last_batch_sequence + 1


def assert_checkpoint_compatible(
    checkpoint: BatchCheckpoint | None,
    *,
    profile: ExtractionProfile,
    source_snapshot_marker: str | None,
) -> None:
    if checkpoint is None:
        return
    if checkpoint.last_batch_sequence < 0:
        raise Layer2Error(
            Layer2ErrorCode.L2_CHECKPOINT_INVALID,
            "Checkpoint sequence is invalid",
        )
    if checkpoint.profile_version != profile.profile_version:
        raise Layer2Error(
            Layer2ErrorCode.L2_CHECKPOINT_INVALID,
            "Checkpoint profile version does not match the extraction profile",
        )
    if (
        source_snapshot_marker is not None
        and checkpoint.source_snapshot_marker is not None
        and checkpoint.source_snapshot_marker != source_snapshot_marker
    ):
        raise Layer2Error(
            Layer2ErrorCode.L2_CHECKPOINT_INVALID,
            "Checkpoint source snapshot marker does not match",
        )
