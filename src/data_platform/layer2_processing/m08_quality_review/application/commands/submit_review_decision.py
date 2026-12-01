from datetime import datetime

from data_platform.layer2_processing.m08_quality_review.domain.decisions import (
    ReviewDecision,
    reuse_duplicate,
)
from data_platform.layer2_processing.m08_quality_review.domain.effects import OutcomeEffect
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask


def submit(
    *,
    task: ReviewTask,
    decision: ReviewDecision,
    claimant: str,
    lease_id: str,
    now: datetime,
    expected_version: int,
    expected_target_version: int,
    expected_generation: int,
    existing: ReviewDecision | None = None,
    input_binding_hash: str,
) -> tuple[ReviewTask, ReviewDecision, OutcomeEffect]:
    if existing is not None:
        return (
            task,
            reuse_duplicate(existing, decision.request_hash),
            OutcomeEffect(decision.decision_id, task.target_id, input_binding_hash),
        )
    terminal = task.accept_decision(
        decision.action,
        claimant,
        lease_id,
        now,
        expected_version,
        expected_target_version,
        expected_generation,
    )
    return (
        terminal,
        decision,
        OutcomeEffect(decision.decision_id, task.target_id, input_binding_hash),
    )


__all__ = ["submit"]
