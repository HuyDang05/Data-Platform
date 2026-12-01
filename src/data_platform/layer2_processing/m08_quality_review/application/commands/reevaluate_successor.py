from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet


def close_owner_dependency(wait_set: WaitSet, task_id: str, outcome_id: str) -> WaitSet:
    after_human = wait_set.close("HUMAN", task_id)
    return after_human.close("OWNER", outcome_id)


__all__ = ["close_owner_dependency"]
