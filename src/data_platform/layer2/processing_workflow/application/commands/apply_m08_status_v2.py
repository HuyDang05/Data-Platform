"""Apply typed M08 blocker and final-completion projections to M01."""

from dataclasses import dataclass, replace

from data_platform.layer2.processing_workflow.public.v2.review import (
    M08FinalCompletionV2,
    M08WaitSetStatusV2,
)


@dataclass(frozen=True, slots=True)
class M08RunProjection:
    run_id: str
    generation: int
    review_state: str = "NONE"
    publication_state: str = "NOT_STARTED"
    manifest_id: str | None = None


def apply_wait_set(current: M08RunProjection, status: M08WaitSetStatusV2) -> M08RunProjection:
    if str(status.run_id) != current.run_id or status.generation != current.generation:
        raise ValueError("L2-REVIEW-STALE")
    waiting = bool(status.human_blockers or status.owner_effect_blockers or status.quality_blockers)
    return replace(current, review_state="WAITING_REVIEW" if waiting else "RESOLVED")


def apply_completion(
    current: M08RunProjection, completion: M08FinalCompletionV2
) -> M08RunProjection:
    if str(completion.run_id) != current.run_id or completion.generation != current.generation:
        raise ValueError("L2-PUBLICATION-STALE")
    return replace(
        current, publication_state=completion.outcome, manifest_id=completion.manifest_ref.id
    )


__all__ = ["M08RunProjection", "apply_completion", "apply_wait_set"]
