"""Submit a human APPROVE decision. Proposal rows stay immutable."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.reviewer_directory import ReviewerDirectory
from data_platform.layer1.application.use_cases.claim_review_task import raise_eligibility
from data_platform.layer1.application.use_cases.list_review_queue import reviewer_profile
from data_platform.layer1.contracts.errors import (
    Layer1V6ErrorCode,
    ResourceNotFoundError,
    ReviewContractError,
)
from data_platform.layer1.contracts.v6.review import SubmitDecisionRequest
from data_platform.layer1.domain.eligibility import EligibilityError, assert_can_decide
from data_platform.layer1.domain.review_decision import (
    ReviewAction,
    ReviewDecision,
    ReviewVote,
    VerifiedAnnotation,
    create_approve_decision,
)
from data_platform.layer1.domain.review_states import QuorumStatus, is_terminal
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class SubmitDecisionResult:
    decision: ReviewDecision
    task: ReviewTask
    created: bool


class SubmitReviewDecision:
    def __init__(
        self,
        repository: CatalogRepository,
        directory: ReviewerDirectory,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._directory = directory
        self._clock = clock

    def execute(
        self,
        task_id: UUID,
        body: SubmitDecisionRequest,
        *,
        expected_version: int,
        idempotency_key: str,
        context: AccessContext,
    ) -> SubmitDecisionResult:
        reviewer = reviewer_profile(self._directory, context.actor_id)
        now = self._clock.now()
        with self._repository.transaction() as unit:
            existing = unit.find_review_decision_by_idempotency(
                context.tenant_id, idempotency_key
            )
            if existing is not None:
                task = unit.load_review_task(context.tenant_id, task_id)
                if task is None:
                    raise ResourceNotFoundError("Review task was not found")
                return SubmitDecisionResult(
                    decision=_decision_from_record(existing),
                    task=task,
                    created=False,
                )
            task = unit.load_review_task(context.tenant_id, task_id)
            if task is None:
                raise ResourceNotFoundError("Review task was not found")
            if is_terminal(task.status):
                raise ReviewContractError(
                    Layer1V6ErrorCode.REVIEW_ALREADY_DECIDED,
                    "Review task already has a final decision",
                )
            if task.claimed_by is None:
                raise ReviewContractError(
                    Layer1V6ErrorCode.REVIEW_ASSIGNMENT_REQUIRED,
                    "Review task must be claimed before a decision",
                )
            try:
                assert_can_decide(task, reviewer, context.tenant_id)
            except EligibilityError as error:
                raise_eligibility(error)
            if body.action != "APPROVE":
                raise ReviewContractError(
                    Layer1V6ErrorCode.INVALID_REVIEW_ACTION,
                    "Only APPROVE is supported in this slice",
                )
            if task.version != expected_version:
                raise ReviewContractError(
                    Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT,
                    "Review task version does not match",
                )
            claims = tuple(unit.list_semantic_claims(task.tenant_id, task.classification_run_id))
            links = tuple(unit.list_evidence_links(task.tenant_id, task.classification_run_id))
            proposal = unit.load_annotation_proposal(task.tenant_id, task.classification_run_id)
            decision = create_approve_decision(
                task,
                reviewer_id=context.actor_id,
                claims=claims,
                evidence_links=links,
                idempotency_key=idempotency_key,
                now=now,
                reason=body.reason,
            )
            approved = task.apply_approve()
            stored = unit.persist_review_task(approved, expected_version=expected_version)
            unit.insert_review_decision(_decision_row(decision, stored))
            unit.insert_review_vote(_vote_row(decision))
            unit.persist_verified_annotations(
                tuple(item.as_record() for item in decision.annotations)
            )
            if decision.publish_eligible:
                unit.insert_publish_eligibility(
                    _eligibility_row(decision, stored, context.correlation_id, now)
                )
            unit.append_review_outbox(
                event_type="review.decided",
                tenant_id=stored.tenant_id,
                review_task_id=stored.id,
                task_version=stored.version,
                payload=_decided_payload(decision, stored, now, context.correlation_id),
                correlation_id=context.correlation_id,
                causation_id=stored.id,
                occurred_at=now,
            )
            unit.record_review_audit(
                {
                    "action": "review.approve",
                    "target_type": "review_task",
                    "target_id": stored.id,
                    "result": "succeeded",
                    "actor_id": context.actor_id,
                    "occurred_at": now,
                    "proposal_id": None if proposal is None else proposal.get("proposal_id"),
                    "proposal_state": None if proposal is None else proposal.get("state"),
                }
            )
            del proposal
            return SubmitDecisionResult(decision=decision, task=stored, created=True)


def _decision_row(decision: ReviewDecision, task: ReviewTask) -> dict[str, object]:
    return {
        "id": decision.id,
        "tenant_id": decision.tenant_id,
        "task_id": decision.task_id,
        "task_version_seen": decision.task_version_seen,
        "task_version_after": task.version,
        "action": decision.action.value,
        "reviewer_id": decision.reviewer_id,
        "reason": decision.reason,
        "idempotency_key": decision.idempotency_key,
        "quorum_status_after": decision.quorum_status_after.value,
        "publish_eligible": decision.publish_eligible,
        "occurred_at": decision.occurred_at,
        "annotations": tuple(item.as_record() for item in decision.annotations),
        "vote": {
            "id": decision.vote.id,
            "tenant_id": decision.vote.tenant_id,
            "task_id": decision.vote.task_id,
            "decision_id": decision.vote.decision_id,
            "reviewer_id": decision.vote.reviewer_id,
            "action": decision.vote.action.value,
            "occurred_at": decision.vote.occurred_at,
        },
    }


def _vote_row(decision: ReviewDecision) -> dict[str, object]:
    vote = decision.vote
    return {
        "id": vote.id,
        "tenant_id": vote.tenant_id,
        "task_id": vote.task_id,
        "decision_id": vote.decision_id,
        "reviewer_id": vote.reviewer_id,
        "action": vote.action.value,
        "occurred_at": vote.occurred_at,
    }


def _eligibility_row(
    decision: ReviewDecision,
    task: ReviewTask,
    correlation_id: UUID,
    now: datetime,
) -> dict[str, object]:
    return {
        "schema_version": "6.0",
        "producer": "data-platform-api",
        "command_id": uuid4(),
        "tenant_id": task.tenant_id,
        "asset_id": task.asset_id,
        "asset_version": task.asset_version,
        "review_task_id": task.id,
        "decision_id": decision.id,
        "verified_annotation_ids": [str(item) for item in decision.annotation_ids],
        "eligible": True,
        "created_at": now,
        "correlation_id": correlation_id,
        "occurred_at": now,
    }


def _decided_payload(
    decision: ReviewDecision,
    task: ReviewTask,
    occurred_at: datetime,
    correlation_id: UUID,
) -> dict[str, object]:
    occurred = occurred_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return {
        "schema_version": "6.0",
        "producer": "data-platform-api",
        "event_id": str(uuid4()),
        "event_type": "review.decided",
        "tenant_id": task.tenant_id,
        "review_task_id": str(task.id),
        "task_version": task.version,
        "occurred_at": occurred,
        "correlation_id": str(correlation_id),
        "causation_id": str(task.id),
        "decision_id": str(decision.id),
        "action": decision.action.value,
        "asset_id": str(task.asset_id),
        "asset_version": task.asset_version,
        "verified_annotation_ids": [str(item) for item in decision.annotation_ids],
        "reviewer_id": decision.reviewer_id,
        "quorum_status": decision.quorum_status_after.value,
        "publish_eligible": decision.publish_eligible,
    }


def _decision_from_record(record: Mapping[str, object]) -> ReviewDecision:
    vote_raw = record.get("vote") if isinstance(record.get("vote"), dict) else {}
    vote_raw = vote_raw if isinstance(vote_raw, dict) else {}
    annotations_raw = record.get("annotations") or ()
    annotations: list[VerifiedAnnotation] = []
    for item in annotations_raw:  # type: ignore[union-attr]
        if not isinstance(item, dict):
            continue
        claim = item.get("claim_id")
        annotations.append(
            VerifiedAnnotation(
                id=UUID(str(item.get("annotation_id") or item.get("id"))),
                annotation_version=int(item.get("annotation_version") or 1),
                tenant_id=str(item.get("tenant_id") or record["tenant_id"]),
                asset_id=UUID(str(item.get("asset_id"))),
                asset_version=int(item.get("asset_version") or 1),
                target_level=str(item.get("target_level") or "ASSET"),
                field_name=None if item.get("field_name") is None else str(item.get("field_name")),
                annotation_type=str(
                    item.get("annotation_type") or item.get("claim_type") or "DESCRIPTION"
                ),
                verified_value=str(item.get("verified_value") or ""),
                controlled_ref=(
                    None if item.get("controlled_ref") is None else str(item.get("controlled_ref"))
                ),
                status=str(item.get("status") or "VERIFIED"),
                proposal_id=UUID(str(item.get("proposal_id"))),
                claim_id=None if claim is None else UUID(str(claim)),
                decision_id=UUID(str(record["id"])),
                evidence_ids=tuple(str(value) for value in (item.get("evidence_ids") or ())),
                verified_at=item.get("verified_at") or record["occurred_at"],  # type: ignore[arg-type]
                policy_version=str(item.get("policy_version") or ""),
                effective=bool(item.get("effective", True)),
            )
        )
    action = ReviewAction(str(record["action"]))
    decision_id = UUID(str(record["id"]))
    vote = ReviewVote(
        id=UUID(str(vote_raw.get("id") or uuid4())),
        tenant_id=str(record["tenant_id"]),
        task_id=UUID(str(record["task_id"])),
        decision_id=decision_id,
        reviewer_id=str(record["reviewer_id"]),
        action=action,
        occurred_at=record["occurred_at"],  # type: ignore[arg-type]
    )
    return ReviewDecision(
        id=decision_id,
        tenant_id=str(record["tenant_id"]),
        task_id=UUID(str(record["task_id"])),
        task_version_seen=int(record["task_version_seen"]),
        action=action,
        reviewer_id=str(record["reviewer_id"]),
        reason=None if record.get("reason") is None else str(record.get("reason")),
        idempotency_key=str(record["idempotency_key"]),
        quorum_status_after=QuorumStatus(str(record["quorum_status_after"])),
        publish_eligible=bool(record["publish_eligible"]),
        occurred_at=record["occurred_at"],  # type: ignore[arg-type]
        vote=vote,
        annotations=tuple(annotations),
    )

    vote_raw = record.get("vote") if isinstance(record.get("vote"), dict) else {}
    vote_raw = vote_raw if isinstance(vote_raw, dict) else {}
    annotations_raw = record.get("annotations") or ()
    annotations: list[VerifiedAnnotation] = []
    for item in annotations_raw:  # type: ignore[union-attr]
        if not isinstance(item, dict):
            continue
        claim = item.get("claim_id")
        annotations.append(
            VerifiedAnnotation(
                id=UUID(str(item.get("annotation_id") or item.get("id"))),
                annotation_version=int(item.get("annotation_version") or 1),
                tenant_id=str(item.get("tenant_id") or record["tenant_id"]),
                asset_id=UUID(str(item.get("asset_id"))),
                asset_version=int(item.get("asset_version") or 1),
                target_level=str(item.get("target_level") or "ASSET"),
                field_name=None if item.get("field_name") is None else str(item.get("field_name")),
                annotation_type=str(
                    item.get("annotation_type") or item.get("claim_type") or "DESCRIPTION"
                ),
                verified_value=str(item.get("verified_value") or ""),
                controlled_ref=(
                    None if item.get("controlled_ref") is None else str(item.get("controlled_ref"))
                ),
                status=str(item.get("status") or "VERIFIED"),
                proposal_id=UUID(str(item.get("proposal_id"))),
                claim_id=None if claim is None else UUID(str(claim)),
                decision_id=UUID(str(record["id"])),
                evidence_ids=tuple(str(value) for value in (item.get("evidence_ids") or ())),
                verified_at=item.get("verified_at") or record["occurred_at"],  # type: ignore[arg-type]
                policy_version=str(item.get("policy_version") or ""),
                effective=bool(item.get("effective", True)),
            )
        )
    action = ReviewAction(str(record["action"]))
    decision_id = UUID(str(record["id"]))
    vote = ReviewVote(
        id=UUID(str(vote_raw.get("id") or uuid4())),
        tenant_id=str(record["tenant_id"]),
        task_id=UUID(str(record["task_id"])),
        decision_id=decision_id,
        reviewer_id=str(record["reviewer_id"]),
        action=action,
        occurred_at=record["occurred_at"],  # type: ignore[arg-type]
    )
    return ReviewDecision(
        id=decision_id,
        tenant_id=str(record["tenant_id"]),
        task_id=UUID(str(record["task_id"])),
        task_version_seen=int(record["task_version_seen"]),
        action=action,
        reviewer_id=str(record["reviewer_id"]),
        reason=None if record.get("reason") is None else str(record.get("reason")),
        idempotency_key=str(record["idempotency_key"]),
        quorum_status_after=QuorumStatus(str(record["quorum_status_after"])),
        publish_eligible=bool(record["publish_eligible"]),
        occurred_at=record["occurred_at"],  # type: ignore[arg-type]
        vote=vote,
        annotations=tuple(annotations),
    )
