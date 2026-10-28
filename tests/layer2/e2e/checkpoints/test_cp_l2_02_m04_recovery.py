from datetime import UTC, datetime, timedelta
from uuid import UUID

from data_platform.layer2.cleaning_normalization.domain import NormalizationSession, SessionState
from data_platform.layer2.cleaning_normalization.infrastructure.recovery import recovery_candidates


def test_local_recovery_keeps_one_effect_and_does_not_claim_checkpoint_pass() -> None:
    now = datetime.now(UTC)
    session = NormalizationSession(
        "org",
        UUID(int=1),
        "a" * 64,
        SessionState.RETRY_WAIT,
        1,
        3,
        now + timedelta(minutes=1),
        checkpoint_id=UUID(int=2),
    )
    recovered = recovery_candidates((session, session), now=now)
    assert {item.semantic_effect_key for item in recovered} == {"a" * 64}
    assert all(item.checkpoint_id == UUID(int=2) for item in recovered)
