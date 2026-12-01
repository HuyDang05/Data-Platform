from data_platform.layer2_processing.m08_quality_review.domain.effects import OutcomeEffect
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet


def safe_review_projection(
    task: ReviewTask, effect: OutcomeEffect | None, wait_set: WaitSet
) -> dict[str, object]:
    return {
        "task_id": task.task_id,
        "task_version": task.version,
        "state": task.state.value,
        "effect_state": effect.state.value if effect else None,
        "wait_status": wait_set.status.value,
    }


__all__ = ["safe_review_projection"]
