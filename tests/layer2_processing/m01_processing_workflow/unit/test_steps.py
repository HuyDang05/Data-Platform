from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain import StepRun


def test_claim_increments_attempt_and_fence() -> None:
    step = StepRun(
        UUID(int=1), UUID(int=2), "asset:read", state="READY", semantic_effect_key="a" * 64
    )
    claimed = step.claim(
        owner="worker", expires_at=datetime(2030, 1, 1, tzinfo=UTC), max_attempts=3
    )
    assert (claimed.state, claimed.attempt, claimed.fencing_token) == ("DISPATCHED", 1, 1)
    assert claimed.accepts_token(1)
    assert not claimed.accepts_token(0)
