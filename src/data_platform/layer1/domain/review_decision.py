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


_ASSET_LEVEL_PATHS = frozenset(
    {
        "purpose",
        "domain",
        "concept",
        "description",
        "owner_team",
        "data_steward",
        "retention",
        "criticality",
        "sensitivity",
    }
)
_PATH_BY_TYPE = {
    "DOMAIN": "domain",
    "CONCEPT": "concept",
    "ENTITY": "concept",
    "DESCRIPTION": "description",
    "PURPOSE": "purpose",
    "SENSITIVITY": "sensitivity",
    "PII": "pii",
    "OWNER_TEAM": "owner_team",
    "DATA_STEWARD": "data_steward",
    "RETENTION": "retention",
    "CRITICALITY": "criticality",
}


class ReviewAction(StrEnum):
    APPROVE = "APPROVE"
    APPROVE_WITH_EDITS = "APPROVE_WITH_EDITS"
    REJECT = "REJECT"
    REQUEST_MORE_CONTEXT = "REQUEST_MORE_CONTEXT"


class CorrectionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class ControlledVocabulary:
    glossary_term_ids: frozenset[str]
    owner_team_ids: frozenset[str]
    steward_ids: frozenset[str]
    retention_policy_ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class FieldCorrection:
    id: UUID
    claim_id: UUID
    field_path: str
    old_value: str
    new_value: str
    reason: str
    controlled_ref: str | None

    def as_record(self) -> dict[str, object]:
        return {
            "id": self.id,
            "claim_id": self.claim_id,
            "field_path": self.field_path,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "reason": self.reason,
            "controlled_ref": self.controlled_ref,
        }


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
    corrections: tuple[FieldCorrection, ...] = ()
    missing_information: str | None = None
    rejected_claim_ids: tuple[UUID, ...] = ()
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
    value_overrides: Mapping[UUID, tuple[str, str | None]] | None = None,
) -> tuple[VerifiedAnnotation, ...]:
    by_claim: dict[str, list[str]] = {}
    for link in evidence_links:
        claim_id = str(link.get("claim_id") or "")
        evidence_id = str(link.get("evidence_id") or "")
        if claim_id and evidence_id:
            by_claim.setdefault(claim_id, []).append(evidence_id)
    overrides = value_overrides or {}
    rows: list[VerifiedAnnotation] = []
    for claim in claims:
        claim_id = UUID(str(claim["claim_id"]))
        field = str(claim.get("target_field_path") or "").strip() or None
        override = overrides.get(claim_id)
        if override is None:
            verified_value = str(claim.get("proposed_value") or "")
            controlled = None if claim.get("term_id") is None else str(claim.get("term_id"))
        else:
            verified_value, controlled = override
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
                verified_value=verified_value,
                controlled_ref=controlled,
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


def validate_field_corrections(
    raw: Sequence[Mapping[str, object]],
    claims: Sequence[Mapping[str, object]],
    vocabulary: ControlledVocabulary,
    asset_fields: Sequence[str],
) -> tuple[FieldCorrection, ...]:
    if not raw:
        raise CorrectionError(
            "INVALID_CORRECTION",
            "APPROVE_WITH_EDITS requires at least one field correction",
        )
    by_id = {UUID(str(claim["claim_id"])): claim for claim in claims}
    known_fields = frozenset(asset_fields)
    rows: list[FieldCorrection] = []
    for item in raw:
        reason = str(item.get("reason") or "").strip()
        if not reason:
            raise CorrectionError("REASON_REQUIRED", "Each field correction requires a reason")
        claim_id = UUID(str(item["claim_id"]))
        claim = by_id.get(claim_id)
        if claim is None:
            raise CorrectionError("INVALID_CORRECTION", "Correction claim is not on this proposal")
        field_path = str(item.get("field_path") or "").strip()
        if not field_path:
            raise CorrectionError("INVALID_CORRECTION", "Correction field_path is required")
        claim_type = _annotation_type(claim)
        expected = str(claim.get("target_field_path") or "").strip()
        allowed_paths = {
            path
            for path in (expected, claim_type.lower(), _PATH_BY_TYPE.get(claim_type, ""))
            if path
        }
        if field_path not in allowed_paths:
            raise CorrectionError("INVALID_CORRECTION", "Correction field is not in editable scope")
        if field_path not in _ASSET_LEVEL_PATHS and field_path not in known_fields:
            raise CorrectionError(
                "INVALID_CORRECTION",
                "Correction field is not on the asset version",
            )
        new_value = str(item.get("new_value") or "").strip()
        if not new_value:
            raise CorrectionError("INVALID_CORRECTION", "Correction new_value is required")
        controlled = item.get("controlled_ref")
        controlled_ref = None if controlled is None else str(controlled).strip() or None
        _assert_controlled(claim_type, field_path, new_value, controlled_ref, vocabulary)
        rows.append(
            FieldCorrection(
                id=uuid4(),
                claim_id=claim_id,
                field_path=field_path,
                old_value=str(claim.get("proposed_value") or ""),
                new_value=new_value,
                reason=reason,
                controlled_ref=controlled_ref,
            )
        )
    return tuple(rows)


def create_approve_with_edits_decision(
    task: ReviewTask,
    *,
    reviewer_id: str,
    claims: Sequence[Mapping[str, object]],
    evidence_links: Sequence[Mapping[str, object]],
    corrections: Sequence[Mapping[str, object]],
    vocabulary: ControlledVocabulary,
    asset_fields: Sequence[str],
    idempotency_key: str,
    now: datetime,
    reason: str | None = None,
) -> ReviewDecision:
    if not reviewer_id.strip() or reviewer_id in {"system", "automation"}:
        forbid_auto_approve()
    if not is_decidable(task.status):
        raise ValueError("review decision requires CLAIMED status")
    if not (reason or "").strip():
        raise CorrectionError("REASON_REQUIRED", "APPROVE_WITH_EDITS requires a reason")
    applied = validate_field_corrections(corrections, claims, vocabulary, asset_fields)
    decision_id = uuid4()
    vote = ReviewVote(
        id=uuid4(),
        tenant_id=task.tenant_id,
        task_id=task.id,
        decision_id=decision_id,
        reviewer_id=reviewer_id,
        action=ReviewAction.APPROVE_WITH_EDITS,
        occurred_at=now,
    )
    overrides = {item.claim_id: (item.new_value, item.controlled_ref) for item in applied}
    annotations = verified_from_claims(
        task,
        decision_id=decision_id,
        claims=claims,
        evidence_links=evidence_links,
        now=now,
        value_overrides=overrides,
    )
    p1_satisfied = task.required_approval_count == 1
    return ReviewDecision(
        id=decision_id,
        tenant_id=task.tenant_id,
        task_id=task.id,
        task_version_seen=task.version,
        action=ReviewAction.APPROVE_WITH_EDITS,
        reviewer_id=reviewer_id,
        reason=reason,
        idempotency_key=idempotency_key,
        quorum_status_after=QuorumStatus.SATISFIED if p1_satisfied else QuorumStatus.PENDING,
        publish_eligible=p1_satisfied and bool(annotations),
        occurred_at=now,
        vote=vote,
        annotations=annotations,
        corrections=applied,
    )


def _assert_controlled(
    claim_type: str,
    field_path: str,
    new_value: str,
    controlled_ref: str | None,
    vocabulary: ControlledVocabulary,
) -> None:
    kind = claim_type if claim_type in _ALLOWED_TYPES else ""
    path = field_path.lower()
    if path in {"domain", "concept"} or kind in {"DOMAIN", "CONCEPT", "ENTITY"}:
        ref = controlled_ref or new_value
        if ref not in vocabulary.glossary_term_ids:
            raise CorrectionError(
                "GLOSSARY_TERM_INVALID",
                "Glossary term is not in the closed snapshot",
            )
        return
    if path == "owner_team" or kind == "OWNER_TEAM":
        ref = controlled_ref or new_value
        if ref not in vocabulary.owner_team_ids:
            raise CorrectionError(
                "OWNER_REFERENCE_INVALID",
                "Owner team is not in the fixture catalog",
            )
        return
    if path == "data_steward" or kind == "DATA_STEWARD":
        ref = controlled_ref or new_value
        if ref not in vocabulary.steward_ids:
            raise CorrectionError(
                "OWNER_REFERENCE_INVALID",
                "Steward is not in the fixture catalog",
            )
        return
    if path == "retention" or kind == "RETENTION":
        ref = controlled_ref or new_value
        if ref not in vocabulary.retention_policy_ids:
            raise CorrectionError(
                "RETENTION_POLICY_INVALID",
                "Retention policy is not in the fixture catalog",
            )


def _require_human_reason(reason: str | None, *, action: str) -> str:
    text = (reason or "").strip()
    if not text:
        raise CorrectionError("REASON_REQUIRED", f"{action} requires a reason")
    return text


def create_reject_decision(
    task: ReviewTask,
    *,
    reviewer_id: str,
    claims: Sequence[Mapping[str, object]],
    idempotency_key: str,
    now: datetime,
    reason: str | None,
) -> ReviewDecision:
    if not reviewer_id.strip() or reviewer_id in {"system", "automation"}:
        forbid_auto_approve()
    if not is_decidable(task.status):
        raise ValueError("review decision requires CLAIMED status")
    stored_reason = _require_human_reason(reason, action="REJECT")
    decision_id = uuid4()
    vote = ReviewVote(
        id=uuid4(),
        tenant_id=task.tenant_id,
        task_id=task.id,
        decision_id=decision_id,
        reviewer_id=reviewer_id,
        action=ReviewAction.REJECT,
        occurred_at=now,
    )
    rejected = tuple(UUID(str(claim["claim_id"])) for claim in claims if claim.get("claim_id"))
    return ReviewDecision(
        id=decision_id,
        tenant_id=task.tenant_id,
        task_id=task.id,
        task_version_seen=task.version,
        action=ReviewAction.REJECT,
        reviewer_id=reviewer_id,
        reason=stored_reason,
        idempotency_key=idempotency_key,
        quorum_status_after=QuorumStatus.SATISFIED,
        publish_eligible=False,
        occurred_at=now,
        vote=vote,
        annotations=(),
        rejected_claim_ids=rejected,
    )


def create_more_context_decision(
    task: ReviewTask,
    *,
    reviewer_id: str,
    claims: Sequence[Mapping[str, object]],
    idempotency_key: str,
    now: datetime,
    reason: str | None,
    missing_information: str | None,
    claim_ids: Sequence[UUID] = (),
) -> ReviewDecision:
    if not reviewer_id.strip() or reviewer_id in {"system", "automation"}:
        forbid_auto_approve()
    if not is_decidable(task.status):
        raise ValueError("review decision requires CLAIMED status")
    stored_reason = _require_human_reason(reason, action="REQUEST_MORE_CONTEXT")
    gap = (missing_information or "").strip()
    if not gap:
        raise CorrectionError(
            "REASON_REQUIRED",
            "REQUEST_MORE_CONTEXT requires missing information",
        )
    selected = tuple(claim_ids)
    if not selected:
        selected = tuple(
            UUID(str(claim["claim_id"])) for claim in claims if claim.get("claim_id")
        )
    decision_id = uuid4()
    vote = ReviewVote(
        id=uuid4(),
        tenant_id=task.tenant_id,
        task_id=task.id,
        decision_id=decision_id,
        reviewer_id=reviewer_id,
        action=ReviewAction.REQUEST_MORE_CONTEXT,
        occurred_at=now,
    )
    return ReviewDecision(
        id=decision_id,
        tenant_id=task.tenant_id,
        task_id=task.id,
        task_version_seen=task.version,
        action=ReviewAction.REQUEST_MORE_CONTEXT,
        reviewer_id=reviewer_id,
        reason=stored_reason,
        idempotency_key=idempotency_key,
        quorum_status_after=QuorumStatus.PENDING,
        publish_eligible=False,
        occurred_at=now,
        vote=vote,
        annotations=(),
        missing_information=gap,
        rejected_claim_ids=selected,
    )


@dataclass(frozen=True, slots=True)
class ReverificationLink:
    id: UUID
    tenant_id: str
    previous_task_id: UUID
    previous_decision_id: UUID | None
    new_task_id: UUID
    created_at: datetime

    def as_record(self) -> dict[str, object]:
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "previous_task_id": self.previous_task_id,
            "previous_decision_id": self.previous_decision_id,
            "new_task_id": self.new_task_id,
            "created_at": self.created_at,
        }
