from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    NormalizationSession,
    SessionState,
    assert_successor,
    record_checkpoint,
)


def test_session_fencing_and_checkpoint_monotonicity() -> None:
    session = NormalizationSession(
        "org",
        UUID(int=1),
        "a" * 64,
        SessionState.RECEIVED,
        3,
        0,
        datetime(2027, 1, 1, tzinfo=UTC),
    )
    resolving = session.transition(SessionState.RESOLVING_INPUT, fence=3)
    assert resolving.revision == 1
    with pytest.raises(ValueError, match="stale"):
        resolving.transition(SessionState.NORMALIZING, fence=2)
    first = record_checkpoint(
        organization_id="org",
        checkpoint_id=UUID(int=2),
        input_checksum="b" * 64,
        policy_binding_digest="c" * 64,
        revision=1,
        next_record_ordinal=1,
        last_unit_receipt_id="d" * 64,
    )
    second = record_checkpoint(
        organization_id="org",
        checkpoint_id=UUID(int=3),
        input_checksum="b" * 64,
        policy_binding_digest="c" * 64,
        revision=2,
        next_record_ordinal=2,
        last_unit_receipt_id="e" * 64,
        predecessor_checkpoint_id=first.checkpoint_id,
    )
    assert_successor(first, second)
