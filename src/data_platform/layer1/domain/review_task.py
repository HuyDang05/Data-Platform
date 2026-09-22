"""Review task identity, version/ETag, priority, and review types for F006."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from data_platform.layer1.domain.review_states import (
    AssignmentStatus,
    QuorumStatus,
    ReviewTaskStatus,
    SlaStatus,
    apply_transition,
    assert_claim_before_decide,
    bump_version,
    is_decidable,
    is_terminal,
)


class ReviewType(StrEnum):
    SEMANTIC_REVIEW = "SEMANTIC_REVIEW"
    SENSITIVITY_PII_REVIEW = "SENSITIVITY_PII_REVIEW"
    CONFLICT_REVIEW = "CONFLICT_REVIEW"
    STALE_REVERIFICATION = "STALE_REVERIFICATION"
    SECURITY_REVIEW = "SECURITY_REVIEW"


class ReviewPriority(StrEnum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ReviewerRole(StrEnum):
    DATA_STEWARD = "DATA_STEWARD"
    DOMAIN_REVIEWER = "DOMAIN_REVIEWER"
    SECURITY_REVIEWER = "SECURITY_REVIEWER"
    PLATFORM_ADMIN = "PLATFORM_ADMIN"


def _aware(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value


@dataclass(frozen=True, slots=True)
class ReviewTask:
    id: UUID
    version: int
    tenant_id: str
    asset_id: UUID
    asset_version: int
    proposal_id: UUID
    classification_run_id: UUID
    input_fingerprint: str
    evidence_fingerprint: str
    review_type: ReviewType
    reason_codes: tuple[str, ...]
    primary_reason_code: str
    required_domain: str | None
    required_role: ReviewerRole
    required_approval_count: int
    priority: ReviewPriority
    status: ReviewTaskStatus
    assignment_status: AssignmentStatus
    claimed_by: str | None
    claimed_at: datetime | None
    sla_due_at: datetime
    sla_status: SlaStatus
    quorum_status: QuorumStatus
    policy_version: str
    correlation_id: UUID
    causation_id: UUID | None
    idempotency_key: str
    created_at: datetime

    def etag(self) -> int:
        return self.version

    def decidable(self) -> bool:
        return is_decidable(self.status)

    def terminal(self) -> bool:
        return is_terminal(self.status)

    def require_claimed_for_decision(self) -> None:
        assert_claim_before_decide(self.status)

    def with_bumped_version(self) -> ReviewTask:
        return replace(self, version=bump_version(self.version))

    def apply_claim(self, actor_id: str, *, now: datetime) -> ReviewTask:
        if self.status is ReviewTaskStatus.CLAIMED and self.claimed_by == actor_id:
            return self
        apply_transition(self.status, ReviewTaskStatus.CLAIMED)
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.CLAIMED,
            assignment_status=AssignmentStatus.CLAIMED,
            claimed_by=actor_id,
            claimed_at=_aware(now, "claimed_at"),
        )

    def apply_reassign(self, to_actor_id: str, *, now: datetime) -> ReviewTask:
        if is_terminal(self.status):
            raise ValueError("cannot reassign a terminal review task")
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.CLAIMED,
            assignment_status=AssignmentStatus.CLAIMED,
            claimed_by=to_actor_id,
            claimed_at=_aware(now, "claimed_at"),
        )

    def apply_release(self) -> ReviewTask:
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.PENDING,
            assignment_status=AssignmentStatus.RELEASED,
            claimed_by=None,
            claimed_at=None,
        )

    def apply_approve(self) -> ReviewTask:
        apply_transition(self.status, ReviewTaskStatus.APPROVED)
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.APPROVED,
            quorum_status=QuorumStatus.SATISFIED,
        )

    def apply_approve_with_edits(self) -> ReviewTask:
        apply_transition(self.status, ReviewTaskStatus.APPROVED_WITH_EDITS)
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.APPROVED_WITH_EDITS,
            quorum_status=QuorumStatus.SATISFIED,
        )

    def apply_reject(self) -> ReviewTask:
        apply_transition(self.status, ReviewTaskStatus.REJECTED)
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.REJECTED,
            quorum_status=QuorumStatus.SATISFIED,
        )

    def apply_more_context(self) -> ReviewTask:
        apply_transition(self.status, ReviewTaskStatus.MORE_CONTEXT)
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.MORE_CONTEXT,
            quorum_status=QuorumStatus.PENDING,
        )

    def apply_stale(self) -> ReviewTask:
        if self.status is ReviewTaskStatus.STALE:
            return self
        apply_transition(self.status, ReviewTaskStatus.STALE)
        return replace(
            self,
            version=bump_version(self.version),
            status=ReviewTaskStatus.STALE,
        )


def create_review_task(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    proposal_id: UUID,
    classification_run_id: UUID,
    input_fingerprint: str,
    evidence_fingerprint: str,
    review_type: ReviewType,
    reason_codes: tuple[str, ...],
    required_domain: str | None,
    required_role: ReviewerRole,
    required_approval_count: int,
    priority: ReviewPriority,
    sla_due_at: datetime,
    policy_version: str,
    correlation_id: UUID,
    idempotency_key: str,
    created_at: datetime,
    causation_id: UUID | None = None,
    task_id: UUID | None = None,
) -> ReviewTask:
    if asset_version < 1:
        raise ValueError("asset_version must be >= 1")
    if required_approval_count < 1:
        raise ValueError("required_approval_count must be >= 1")
    if not reason_codes:
        raise ValueError("reason_codes must not be empty")
    if len(input_fingerprint) != 64:
        raise ValueError("input_fingerprint must be sha256 hex")
    return ReviewTask(
        id=task_id or uuid4(),
        version=1,
        tenant_id=tenant_id,
        asset_id=asset_id,
        asset_version=asset_version,
        proposal_id=proposal_id,
        classification_run_id=classification_run_id,
        input_fingerprint=input_fingerprint,
        evidence_fingerprint=evidence_fingerprint,
        review_type=review_type,
        reason_codes=reason_codes,
        primary_reason_code=reason_codes[0],
        required_domain=required_domain,
        required_role=required_role,
        required_approval_count=required_approval_count,
        priority=priority,
        status=ReviewTaskStatus.PENDING,
        assignment_status=AssignmentStatus.UNASSIGNED,
        claimed_by=None,
        claimed_at=None,
        sla_due_at=_aware(sla_due_at, "sla_due_at"),
        sla_status=SlaStatus.ON_TIME,
        quorum_status=(
            QuorumStatus.NOT_REQUIRED if required_approval_count == 1 else QuorumStatus.PENDING
        ),
        policy_version=policy_version,
        correlation_id=correlation_id,
        causation_id=causation_id,
        idempotency_key=idempotency_key,
        created_at=_aware(created_at, "created_at"),
    )
