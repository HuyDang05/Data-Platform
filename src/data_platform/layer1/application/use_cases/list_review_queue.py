"""List tenant-scoped review tasks visible to the acting reviewer."""

from __future__ import annotations

from collections.abc import Sequence

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.reviewer_directory import ReviewerDirectory
from data_platform.layer1.domain.eligibility import ReviewerProfile, can_see_task
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewPriority, ReviewTask, ReviewType
from data_platform.shared.contracts.access import AccessContext


def reviewer_profile(directory: ReviewerDirectory, actor_id: str) -> ReviewerProfile | None:
    record = directory.get_reviewer(actor_id)
    if record is None:
        return None
    return ReviewerProfile(
        actor_id=record.actor_id,
        roles=record.roles,
        domains=record.domains,
        active=record.active,
        can_reassign=record.can_reassign,
    )


class ListReviewQueue:
    def __init__(self, repository: CatalogRepository, directory: ReviewerDirectory) -> None:
        self._repository = repository
        self._directory = directory

    def execute(
        self,
        context: AccessContext,
        *,
        domain: str | None = None,
        priority: ReviewPriority | None = None,
        status: ReviewTaskStatus | None = None,
        review_type: ReviewType | None = None,
    ) -> Sequence[ReviewTask]:
        reviewer = reviewer_profile(self._directory, context.actor_id)
        with self._repository.transaction() as unit:
            tasks = unit.list_review_tasks(context.tenant_id)
        visible = [
            task
            for task in tasks
            if can_see_task(task, reviewer, context.tenant_id)
            and (domain is None or task.required_domain == domain)
            and (priority is None or task.priority is priority)
            and (status is None or task.status is status)
            and (review_type is None or task.review_type is review_type)
        ]
        return tuple(visible)
