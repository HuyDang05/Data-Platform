# ruff: noqa: ANN001, ANN201

from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    ConflictError,
    ProcessingRun,
    TransitionError,
)


def run(state="PLANNED"):
    return ProcessingRun(
        UUID(int=1),
        "org",
        "a" * 64,
        UUID(int=2),
        "b" * 64,
        state,
        1,
        UUID(int=1),
        None,
        datetime(2030, 1, 1, tzinfo=UTC),
    )


def test_run_transitions_and_revision_conflict() -> None:
    assert run().transition("RUNNING", expected_revision=1).revision == 2
    with pytest.raises(ConflictError):
        run().transition("RUNNING", expected_revision=9)
    with pytest.raises(TransitionError):
        run("SUCCEEDED").transition("RUNNING", expected_revision=1)


def test_replay_has_new_identity_and_lineage() -> None:
    original = run("SUCCEEDED")
    deadline = datetime(2031, 1, 1, tzinfo=UTC)
    replay = original.replay(UUID(int=9), expected_revision=1, deadline_at=deadline)
    assert replay.run_id != original.run_id
    assert replay.replay_of_run_id == original.run_id
    assert replay.snapshot_checksum == original.snapshot_checksum
    assert replay.deadline_at == deadline
