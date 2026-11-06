from data_platform.layer2.quality_review.domain.effects import OutcomeEffect
from data_platform.layer2.quality_review.domain.reviews import ReviewTask
from data_platform.layer2.quality_review.domain.wait_sets import WaitSet


class InMemoryQualityReviewRepository:
    def __init__(self) -> None:
        self.tasks: dict[tuple[str, str], ReviewTask] = {}
        self.effects: dict[tuple[str, str], OutcomeEffect] = {}
        self.wait_sets: dict[tuple[str, str], WaitSet] = {}

    def get_task(self, organization_id: str, task_id: str) -> ReviewTask | None:
        return self.tasks.get((organization_id, task_id))

    def save_task(self, organization_id: str, task: ReviewTask) -> None:
        self.tasks[(organization_id, task.task_id)] = task

    def get_effect(self, organization_id: str, outcome_id: str) -> OutcomeEffect | None:
        return self.effects.get((organization_id, outcome_id))

    def save_effect(self, organization_id: str, effect: OutcomeEffect) -> None:
        self.effects[(organization_id, effect.outcome_id)] = effect

    def save_wait_set(self, organization_id: str, wait_set: WaitSet) -> None:
        self.wait_sets[(organization_id, wait_set.wait_set_id)] = wait_set


__all__ = ["InMemoryQualityReviewRepository"]
