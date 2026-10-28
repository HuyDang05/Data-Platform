"""Bounded recovery candidate selection."""

from datetime import datetime

from data_platform.layer2.cleaning_normalization.domain import NormalizationSession, SessionState


def recovery_candidates(
    sessions: tuple[NormalizationSession, ...],
    *,
    now: datetime,
    limit: int = 100,
) -> tuple[NormalizationSession, ...]:
    eligible = (
        item
        for item in sessions
        if item.state in {SessionState.RETRY_WAIT, SessionState.NORMALIZING, SessionState.SEALING}
        and item.deadline_at > now
    )
    return tuple(
        sorted(eligible, key=lambda item: (item.deadline_at, str(item.session_id)))[:limit]
    )


__all__ = ["recovery_candidates"]
