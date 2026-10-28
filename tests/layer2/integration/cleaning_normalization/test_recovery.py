from datetime import UTC, datetime, timedelta
from uuid import UUID

from data_platform.layer2.cleaning_normalization.domain import NormalizationSession, SessionState
from data_platform.layer2.cleaning_normalization.infrastructure.recovery import recovery_candidates


def test_recovery_selects_only_live_recoverable_sessions() -> None:
    now = datetime.now(UTC)
    sessions = (
        NormalizationSession(
            "org", UUID(int=1), "a" * 64, SessionState.RETRY_WAIT, 1, 0, now + timedelta(minutes=1)
        ),
        NormalizationSession(
            "org", UUID(int=2), "b" * 64, SessionState.SUCCEEDED, 1, 0, now + timedelta(minutes=1)
        ),
        NormalizationSession(
            "org", UUID(int=3), "c" * 64, SessionState.RETRY_WAIT, 1, 0, now - timedelta(minutes=1)
        ),
    )
    assert tuple(item.session_id for item in recovery_candidates(sessions, now=now)) == (
        UUID(int=1),
    )
