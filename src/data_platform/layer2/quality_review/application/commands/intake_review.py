from dataclasses import dataclass
from datetime import datetime, timedelta

from data_platform.layer2.quality_review.domain.requirements import ReviewRequirement
from data_platform.layer2.quality_review.domain.reviews import ReviewTask
from data_platform.layer2.quality_review.domain.wait_sets import WaitSet


@dataclass(slots=True)
class ReviewIntake:
    tasks_by_requirement: dict[str, ReviewTask]

    def execute(self, requirement: ReviewRequirement, task_id: str, now: datetime) -> ReviewTask:
        existing = self.tasks_by_requirement.get(requirement.requirement_id)
        if existing is not None:
            return existing
        task = ReviewTask(
            task_id,
            requirement.target_id,
            requirement.target_version,
            requirement.generation,
            requirement.required_role,
            now + timedelta(hours=72),
        )
        self.tasks_by_requirement[requirement.requirement_id] = task
        return task


def add_human_blocker(wait_set: WaitSet, task_id: str) -> WaitSet:
    return WaitSet(
        wait_set.wait_set_id,
        wait_set.version + 1,
        wait_set.human_blockers | {task_id},
        wait_set.owner_effect_blockers,
        wait_set.quality_blockers,
        wait_set.status,
    )


__all__ = ["ReviewIntake", "add_human_blocker"]
