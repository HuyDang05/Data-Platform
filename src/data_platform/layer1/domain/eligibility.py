"""Reviewer eligibility for queue, claim, reassign, and retained claim rights."""

from __future__ import annotations

from dataclasses import dataclass

from data_platform.layer1.domain.review_states import is_terminal
from data_platform.layer1.domain.review_task import ReviewerRole, ReviewTask

GOVERNANCE_DEFAULT = "GOVERNANCE_DEFAULT"
_ADMIN = ReviewerRole.PLATFORM_ADMIN.value


@dataclass(frozen=True, slots=True)
class ReviewerProfile:
    actor_id: str
    roles: tuple[str, ...]
    domains: tuple[str, ...]
    active: bool
    can_reassign: bool = False


class EligibilityError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def _has_role(reviewer: ReviewerProfile, required: ReviewerRole) -> bool:
    roles = set(reviewer.roles)
    return _ADMIN in roles or required.value in roles


def _has_domain(reviewer: ReviewerProfile, required_domain: str | None) -> bool:
    if _ADMIN in set(reviewer.roles):
        return True
    target = required_domain or GOVERNANCE_DEFAULT
    return target in set(reviewer.domains)


def can_see_task(task: ReviewTask, reviewer: ReviewerProfile | None, tenant_id: str) -> bool:
    if reviewer is None or not reviewer.active:
        return False
    if task.tenant_id != tenant_id:
        return False
    return _has_role(reviewer, task.required_role) and _has_domain(reviewer, task.required_domain)


def assert_same_tenant(task: ReviewTask, tenant_id: str) -> None:
    if task.tenant_id != tenant_id:
        raise EligibilityError("NOT_FOUND", "Review task was not found")


def assert_can_claim(
    task: ReviewTask, reviewer: ReviewerProfile | None, tenant_id: str
) -> None:
    assert_same_tenant(task, tenant_id)
    if reviewer is None or not reviewer.active:
        raise EligibilityError("REVIEWER_NOT_ELIGIBLE", "Reviewer is not eligible")
    if not _has_role(reviewer, task.required_role):
        raise EligibilityError("REVIEWER_NOT_ELIGIBLE", "Reviewer is not eligible")
    if not _has_domain(reviewer, task.required_domain):
        raise EligibilityError("REVIEW_SCOPE_DENIED", "Reviewer is outside the task domain")
    if is_terminal(task.status):
        raise EligibilityError("INVALID_REVIEW_ACTION", "Review task is not claimable")


def assert_can_reassign(
    task: ReviewTask,
    actor: ReviewerProfile | None,
    target: ReviewerProfile | None,
    tenant_id: str,
    *,
    reason: str,
) -> None:
    assert_same_tenant(task, tenant_id)
    if not reason.strip():
        raise EligibilityError("REASON_REQUIRED", "Reassign reason is required")
    if actor is None or not actor.active or not actor.can_reassign:
        raise EligibilityError("REVIEWER_NOT_ELIGIBLE", "Actor cannot reassign review tasks")
    if is_terminal(task.status):
        raise EligibilityError("INVALID_REVIEW_ACTION", "Review task is not reassignable")
    assert_can_claim(task, target, tenant_id)


def assert_can_decide(
    task: ReviewTask, reviewer: ReviewerProfile | None, tenant_id: str
) -> None:
    assert_can_claim(task, reviewer, tenant_id)
    if task.claimed_by is None or reviewer is None or task.claimed_by != reviewer.actor_id:
        raise EligibilityError("REVIEWER_NOT_ELIGIBLE", "Reviewer no longer holds the claim")


def must_release_lost_rights(
    task: ReviewTask, reviewer: ReviewerProfile | None, tenant_id: str
) -> bool:
    if task.claimed_by is None:
        return False
    if task.tenant_id != tenant_id:
        return True
    if reviewer is None or not reviewer.active:
        return True
    return not _has_role(reviewer, task.required_role) or not _has_domain(
        reviewer, task.required_domain
    )
