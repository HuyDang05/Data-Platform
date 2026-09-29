"""Checkpoint compatibility: profile version and snapshot marker."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.checkpoint import (
    BatchCheckpoint,
    assert_checkpoint_compatible,
    next_batch_sequence,
    resume_cursor,
)
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile


def _checkpoint(**overrides: object) -> BatchCheckpoint:
    payload = {
        "last_batch_sequence": 2,
        "cursor_value": "6",
        "profile_version": "extraction-profile-f009-v1",
        "source_snapshot_marker": "fake-snapshot-1",
        "record_count": 6,
        "byte_count": 100,
    }
    payload.update(overrides)
    return BatchCheckpoint(**payload)  # type: ignore[arg-type]


@pytest.mark.unit
def test_resume_skips_committed_sequences() -> None:
    checkpoint = _checkpoint()
    assert next_batch_sequence(checkpoint) == 3
    assert resume_cursor(checkpoint) == "6"
    assert next_batch_sequence(None) == 1
    assert resume_cursor(None) is None


@pytest.mark.unit
def test_profile_version_mismatch_is_invalid() -> None:
    profile = load_extraction_profile()
    with pytest.raises(Layer2Error) as caught:
        assert_checkpoint_compatible(
            _checkpoint(profile_version="other-profile"),
            profile=profile,
            source_snapshot_marker="fake-snapshot-1",
        )
    assert caught.value.code == Layer2ErrorCode.L2_CHECKPOINT_INVALID.value


@pytest.mark.unit
def test_snapshot_marker_mismatch_is_invalid() -> None:
    profile = load_extraction_profile()
    with pytest.raises(Layer2Error) as caught:
        assert_checkpoint_compatible(
            _checkpoint(),
            profile=profile,
            source_snapshot_marker="other-snapshot",
        )
    assert caught.value.code == Layer2ErrorCode.L2_CHECKPOINT_INVALID.value


@pytest.mark.unit
def test_matching_checkpoint_is_accepted() -> None:
    profile = load_extraction_profile()
    assert_checkpoint_compatible(
        _checkpoint(),
        profile=profile,
        source_snapshot_marker="fake-snapshot-1",
    )
