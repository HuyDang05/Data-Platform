import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import InvariantViolation
from data_platform.layer4_access.m01_unified_access.domain.lifecycle import (
    AttemptState,
    QueryAttempt,
)


def test_attempt_is_monotonic_and_terminal() -> None:
    attempt = QueryAttempt("a").advance(AttemptState.VALIDATED)
    with pytest.raises(InvariantViolation):
        attempt.advance(AttemptState.PLANNED)
    terminal = attempt.advance(AttemptState.CANCELLED)
    with pytest.raises(InvariantViolation):
        terminal.advance(AttemptState.FAILED)
