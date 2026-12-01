import pytest

from data_platform.layer2_processing.m05_entity_resolution.domain import (
    ResolutionSession,
    advance,
    freeze,
)


def test_freeze_checkpoint_resume_and_bounds() -> None:
    session = ResolutionSession("s", "org-a", "effect", "input", "policy")
    frozen = freeze(session, ("b", "a"), ("edge",))
    assert freeze(frozen, ("a", "b"), ("edge",)) is frozen
    first = advance(None, "WORK_MANIFEST", 0, None)
    second = advance(first, "CANDIDATE", 10, "r" * 64)
    assert second.predecessor_checksum == first.checksum
    with pytest.raises(ValueError):
        advance(second, "WORK_MANIFEST", 0, None)
    with pytest.raises(ValueError):
        freeze(session, ("a", "b"), (), max_members=1)
