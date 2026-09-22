"""v6 HITL review HTTP contracts. No queue task v4."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer1.contracts.v6.common import StrictLayer1V6Contract
from data_platform.layer1.domain.decision_package import DecisionPackage
from data_platform.layer1.domain.review_decision import ReviewDecision
from data_platform.layer1.domain.review_states import (
    AssignmentStatus,
    QuorumStatus,
    ReviewTaskStatus,
)
from data_platform.layer1.domain.review_task import ReviewPriority, ReviewTask, ReviewType

_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"


class ReviewTaskSummary(StrictLayer1V6Contract):
    schema_version: Literal["6.0"] = "6.0"
    task_id: UUID
    version: int = Field(ge=1)
    tenant_id: str = Field(pattern=_SCOPED_PATTERN)
    asset_id: UUID
    asset_version: int = Field(ge=1)
    proposal_id: UUID
    classification_run_id: UUID
    review_type: ReviewType
    reason_codes: tuple[str, ...] = ()
    required_domain: str | None = None
    required_role: str
    required_approval_count: int = Field(ge=1)
    priority: ReviewPriority
    status: ReviewTaskStatus
    assignment_status: AssignmentStatus
    claimed_by: str | None = None
    sla_due_at: datetime
    quorum_status: QuorumStatus | None = None
    created_at: datetime

    @field_validator("sla_due_at", "created_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


def review_task_summary(task: ReviewTask) -> ReviewTaskSummary:
    return ReviewTaskSummary(
        task_id=task.id,
        version=task.version,
        tenant_id=task.tenant_id,
        asset_id=task.asset_id,
        asset_version=task.asset_version,
        proposal_id=task.proposal_id,
        classification_run_id=task.classification_run_id,
        review_type=task.review_type,
        reason_codes=task.reason_codes,
        required_domain=task.required_domain,
        required_role=task.required_role.value,
        required_approval_count=task.required_approval_count,
        priority=task.priority,
        status=task.status,
        assignment_status=task.assignment_status,
        claimed_by=task.claimed_by,
        sla_due_at=task.sla_due_at,
        quorum_status=task.quorum_status,
        created_at=task.created_at,
    )


class EvidenceView(StrictLayer1V6Contract):
    evidence_id: str
    access_filtered: bool
    safe_excerpt: str | None = None
    citation: str | None = None
    document_version: str | None = None
    quality: str | None = None
    retrieval_score: float | None = None


class ClaimView(StrictLayer1V6Contract):
    claim_id: UUID
    claim_type: str
    proposed_value: str
    term_id: str | None = None
    confidence: float = Field(ge=0, le=1)
    confidence_breakdown: dict[str, Any] = Field(default_factory=dict)
    method: str = ""
    explanation: str = ""
    verification_status: Literal["UNVERIFIED", "PROPOSED", "BLOCKED"]
    routing_reason: str | None = None
    evidence: tuple[EvidenceView, ...] = ()


class AssetPackageView(StrictLayer1V6Contract):
    asset_id: UUID
    asset_version: int = Field(ge=1)
    display_name: str
    native_name: str
    asset_type: str
    schema_fingerprint: str
    fqn: str | None = None


class DecisionPackageView(StrictLayer1V6Contract):
    schema_version: Literal["6.0"] = "6.0"
    task: ReviewTaskSummary
    asset: AssetPackageView
    claims: tuple[ClaimView, ...]
    conflicts: tuple[dict[str, Any], ...]
    safety: dict[str, Any] | None
    existing_verified: tuple[dict[str, Any], ...]
    stale: bool = False
    untrusted_content_note: str


def decision_package_view(package: DecisionPackage) -> DecisionPackageView:
    asset = package.asset
    return DecisionPackageView(
        task=review_task_summary(package.task),
        asset=AssetPackageView(
            asset_id=asset.asset_id,
            asset_version=asset.asset_version,
            display_name=asset.display_name,
            native_name=asset.native_name,
            asset_type=asset.asset_type,
            schema_fingerprint=asset.schema_fingerprint,
            fqn=asset.fqn,
        ),
        claims=tuple(
            ClaimView(
                claim_id=claim.claim_id,
                claim_type=claim.claim_type,
                proposed_value=claim.proposed_value,
                term_id=claim.term_id,
                confidence=min(1.0, max(0.0, claim.confidence)),
                confidence_breakdown=claim.confidence_breakdown,
                method=claim.method,
                explanation=claim.explanation,
                verification_status=claim.verification_status,  # type: ignore[arg-type]
                routing_reason=claim.routing_reason,
                evidence=tuple(
                    EvidenceView(
                        evidence_id=item.evidence_id,
                        access_filtered=item.access_filtered,
                        safe_excerpt=item.safe_excerpt,
                        citation=item.citation,
                        document_version=item.document_version,
                        quality=item.quality,
                        retrieval_score=item.retrieval_score,
                    )
                    for item in claim.evidence
                ),
            )
            for claim in package.claims
        ),
        conflicts=tuple(dict(item) for item in package.conflicts),
        safety=None if package.safety is None else dict(package.safety),
        existing_verified=tuple(dict(item) for item in package.existing_verified),
        stale=package.stale,
        untrusted_content_note=package.untrusted_content_note,
    )


class ReassignRequest(StrictLayer1V6Contract):
    to_actor_id: str = Field(min_length=3, max_length=64)
    reason: str = Field(min_length=1, max_length=2000)


class FieldCorrectionInput(StrictLayer1V6Contract):
    claim_id: UUID
    field_path: str = Field(min_length=1, max_length=128)
    new_value: str = Field(min_length=1, max_length=4000)
    reason: str = Field(min_length=1, max_length=2000)
    controlled_ref: str | None = None


class ReviewDecisionView(StrictLayer1V6Contract):
    schema_version: Literal["6.0"] = "6.0"
    decision_id: UUID
    task_id: UUID
    task_version: int = Field(ge=1)
    action: Literal["APPROVE", "APPROVE_WITH_EDITS", "REJECT", "REQUEST_MORE_CONTEXT"]
    reviewer_id: str
    reason: str | None = None
    verified_annotation_ids: tuple[UUID, ...] = ()
    corrections: tuple[dict[str, str], ...] = ()
    quorum_status: QuorumStatus
    publish_eligible: bool
    proposal_unchanged: Literal[True] = True
    occurred_at: datetime

    @field_validator("occurred_at")
    @classmethod
    def decision_timestamp_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


def review_decision_view(decision: ReviewDecision, task_version: int) -> ReviewDecisionView:
    return ReviewDecisionView(
        decision_id=decision.id,
        task_id=decision.task_id,
        task_version=task_version,
        action=decision.action.value,  # type: ignore[arg-type]
        reviewer_id=decision.reviewer_id,
        reason=decision.reason,
        verified_annotation_ids=decision.annotation_ids,
        corrections=tuple(
            {
                "claim_id": str(item.claim_id),
                "field_path": item.field_path,
                "old_value": item.old_value,
                "new_value": item.new_value,
                "reason": item.reason,
            }
            for item in decision.corrections
        ),
        quorum_status=decision.quorum_status_after,
        publish_eligible=decision.publish_eligible,
        occurred_at=decision.occurred_at,
    )


class SubmitDecisionRequest(StrictLayer1V6Contract):
    schema_version: Literal["6.0"] = "6.0"
    action: Literal["APPROVE", "APPROVE_WITH_EDITS", "REJECT", "REQUEST_MORE_CONTEXT"]
    reason: str | None = Field(default=None, max_length=2000)
    missing_information: str | None = Field(default=None, max_length=2000)
    claim_ids: tuple[UUID, ...] = ()
    corrections: tuple[FieldCorrectionInput, ...] = ()
