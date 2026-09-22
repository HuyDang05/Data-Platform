"""P1 review decision: one vote satisfies quorum; verified only from human APPROVE."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4, uuid5

from data_platform.layer1.domain.review_states import (
    QuorumStatus,
    forbid_auto_approve,
    is_decidable,
)
from data_platform.layer1.domain.review_task import ReviewTask

_ANNOTATION_NAMESPACE = UUID("f0060000-0000-4000-8000-000000000006")
_ALLOWED_TYPES = frozenset(
    {
        "DOMAIN",
        "CONCEPT",
        "ENTITY",
        "DESCRIPTION",
        "PURPOSE",
        "SENSITIVITY",
        "PII",
        "OWNER_TEAM",
        "DATA_STEWARD",
        "RETENTION",
        "CRITICALITY",
    }
)


class ReviewAction(StrEnum):
    APPROVE = "APPROVE"
    APPROVE_WITH_EDITS = "APPROVE_WITH_EDITS"
    REJECT = "REJECT"
    REQUEST_MORE_CONTEXT = "REQUEST_MORE_CONTEXT"


@dataclass(frozen=True, slots=True)
class ReviewVote:
    id: UUID
    tenant_id: str
    task_id: UUID
    decision_id: UUID
    reviewer_id: str
    action: ReviewAction
    occurred_at: datetime


@dataclass(frozen=True, slots=True)
class VerifiedAnnotation:
    id: UUID
    annotation_version: int
    tenant_id: str
    asset_id: UUID
    asset_version: int
    target_level: str
    field_name: str | None
    annotation_type: str
    verified_value: str
    controlled_ref: str | None
    status: str
    proposal_id: UUID
    claim_id: UUID | None
    decision_id: UUID
    evidence_ids: tuple[str, ...]
    verified_at: datetime
    policy_version: str
    effective: bool

    def as_record(self) -> dict[str, object]:
        return {
            "annotation_id": self.id,
            "annotation_version": self.annotation_version,
            "tenant_id": self.tenant_id,
            "asset_id": self.asset_id,
            "asset_version": self.asset_version,
            "target_level": self.target_level,
            "field_name": self.field_name,
            "target_field_path": self.field_name or "",
            "annotation_type": self.annotation_type,
            "claim_type": self.annotation_type,
            "verified_value": self.verified_value,
            "proposed_value": self.verified_value,
            "controlled_ref": self.controlled_ref,
            "term_id": self.controlled_ref,
            "status": self.status,
            "proposal_id": self.proposal_id,
            "claim_id": self.claim_id,
            "decision_id": self.decision_id,
            "evidence_ids": self.evidence_ids,
            "verified_at": self.verified_at,
            "policy_version": self.policy_version,
            "effective": self.effective,
        }


@dataclass(frozen=True, slots=True)
class ReviewDecision:
    id: UUID
    tenant_id: str
    task_id: UUID
    task_version_seen: int
    action: ReviewAction
    reviewer_id: str
    reason: str | None
    idempotency_key: str
    quorum_status_after: QuorumStatus
    publish_eligible: bool
    occurred_at: datetime
    vote: ReviewVote
    annotations: tuple[VerifiedAnnotation, ...]
    proposal_unchanged: bool = True

    @property
    def annotation_ids(self) -> tuple[UUID, ...]:
        return tuple(item.id for item in self.annotations)


def _annotation_type(claim: Mapping[str, object]) -> str:
    raw = str(claim.get("claim_type") or "DESCRIPTION").upper()
    return raw if raw in _ALLOWED_TYPES else "DESCRIPTION"


def _target_level(claim: Mapping[str, object]) -> str:
    field = str(claim.get("target_field_path") or "").strip()
    level = str(claim.get("target_level") or ("FIELD" if field else "ASSET"))
    return level if level in {"ASSET", "FIELD"} else "ASSET"


def verified_from_claims(
    task: ReviewTask,
    *,
    decision_id: UUID,
    claims: Sequence[Mapping[str, object]],
    evidence_links: Sequence[Mapping[str, object]],
    now: datetime,
) -> tuple[VerifiedAnnotation, ...]:
    by_claim: dict[str, list[str]] = {}
    for link in evidence_links:
        claim_id = str(link.get("claim_id") or "")
        evidence_id = str(link.get("evidence_id") or "")
        if claim_id and evidence_id:
            by_claim.setdefault(claim_id, []).append(evidence_id)
    rows: list[VerifiedAnnotation] = []
    for claim in claims:
        claim_id = UUID(str(claim["claim_id"]))
        field = str(claim.get("target_field_path") or "").strip() or None
        rows.append(
            VerifiedAnnotation(
                id=uuid5(_ANNOTATION_NAMESPACE, f"{task.id}:{claim_id}"),
                annotation_version=1,
                tenant_id=task.tenant_id,
                asset_id=task.asset_id,
                asset_version=task.asset_version,
                target_level=_target_level(claim),
                field_name=field,
                annotation_type=_annotation_type(claim),
                verified_value=str(claim.get("proposed_value") or ""),
                controlled_ref=None if claim.get("term_id") is None else str(claim.get("term_id")),
                status="VERIFIED",
                proposal_id=task.proposal_id,
                claim_id=claim_id,
                decision_id=decision_id,
                evidence_ids=tuple(by_claim.get(str(claim_id), ())),
                verified_at=now,
                policy_version=task.policy_version,
                effective=True,
            )
        )
    return tuple(item for item in rows if item.verified_value)


def create_approve_decision(
    task: ReviewTask,
    *,
    reviewer_id: str,
    claims: Sequence[Mapping[str, object]],
    evidence_links: Sequence[Mapping[str, object]],
    idempotency_key: str,
    now: datetime,
    reason: str | None = None,
) -> ReviewDecision:
    if not reviewer_id.strip() or reviewer_id in {"system", "automation"}:
        forbid_auto_approve()
    if not is_decidable(task.status):
        raise ValueError("review decision requires CLAIMED status")
    decision_id = uuid4()
    vote = ReviewVote(
        id=uuid4(),
        tenant_id=task.tenant_id,
        task_id=task.id,
        decision_id=decision_id,
        reviewer_id=reviewer_id,
        action=ReviewAction.APPROVE,
        occurred_at=now,
    )
    annotations = verified_from_claims(
        task,
        decision_id=decision_id,
        claims=claims,
        evidence_links=evidence_links,
        now=now,
    )
    p1_satisfied = task.required_approval_count == 1
    return ReviewDecision(
        id=decision_id,
        tenant_id=task.tenant_id,
        task_id=task.id,
        task_version_seen=task.version,
        action=ReviewAction.APPROVE,
        reviewer_id=reviewer_id,
        reason=reason,
        idempotency_key=idempotency_key,
        quorum_status_after=QuorumStatus.SATISFIED if p1_satisfied else QuorumStatus.PENDING,
        publish_eligible=p1_satisfied and bool(annotations),
        occurred_at=now,
        vote=vote,
        annotations=annotations,
    )
