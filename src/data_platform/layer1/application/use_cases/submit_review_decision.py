"""Submit a human APPROVE or APPROVE_WITH_EDITS decision. Proposal rows stay immutable."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.reviewer_directory import ReviewerDirectory
from data_platform.layer1.application.use_cases.claim_review_task import raise_eligibility
from data_platform.layer1.application.use_cases.inspect_review_freshness import (
    inspect_task_freshness,
    persist_stale_if_needed,
)
from data_platform.layer1.application.use_cases.list_review_queue import reviewer_profile
from data_platform.layer1.contracts.errors import (
    Layer1V6ErrorCode,
    ResourceNotFoundError,
    ReviewContractError,
)
from data_platform.layer1.contracts.v6.review import SubmitDecisionRequest
from data_platform.layer1.domain.eligibility import EligibilityError, assert_can_decide
from data_platform.layer1.domain.review_decision import (
    ControlledVocabulary,
    CorrectionError,
    FieldCorrection,
    ReviewAction,
    ReviewDecision,
    ReviewVote,
    VerifiedAnnotation,
    create_approve_decision,
    create_approve_with_edits_decision,
    create_more_context_decision,
    create_reject_decision,
)
from data_platform.layer1.domain.review_feedback import create_feedback_record
from data_platform.layer1.domain.review_states import (
    QuorumStatus,
    assert_expected_version,
    is_terminal,
)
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
        vocabulary: ControlledVocabulary | None = None,
    ) -> None:
        self._repository = repository
        self._directory = directory
        self._clock = clock
        self._vocabulary = vocabulary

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
            try:
                assert_expected_version(task.version, expected_version)
            except ValueError as error:
                raise ReviewContractError(
                    Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT,
                    "Review task version does not match",
                ) from error
            freshness = inspect_task_freshness(unit, task)
            if freshness.stale:
                if not is_terminal(task.status):
                    persist_stale_if_needed(unit, task)
                raise ReviewContractError(
                    Layer1V6ErrorCode(freshness.code.value),
                    "Review inputs are stale and cannot be approved",
                )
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
            if body.action not in {
                "APPROVE",
                "APPROVE_WITH_EDITS",
                "REJECT",
                "REQUEST_MORE_CONTEXT",
            }:
                raise ReviewContractError(
                    Layer1V6ErrorCode.INVALID_REVIEW_ACTION,
                    "Review action is not supported",
                )
            claims = tuple(unit.list_semantic_claims(task.tenant_id, task.classification_run_id))
            links = tuple(unit.list_evidence_links(task.tenant_id, task.classification_run_id))
            conflicts = tuple(
                unit.list_conflict_reports(task.tenant_id, task.classification_run_id)
            )
            proposal = unit.load_annotation_proposal(task.tenant_id, task.classification_run_id)
            try:
                decision = _build_decision(
                    task,
                    body,
                    reviewer_id=context.actor_id,
                    claims=claims,
                    evidence_links=links,
                    asset_fields=_asset_fields(unit, task),
                    vocabulary=self._vocabulary,
                    idempotency_key=idempotency_key,
                    now=now,
                )
            except CorrectionError as error:
                raise ReviewContractError(Layer1V6ErrorCode(error.code), error.message) from error
            stored = unit.persist_review_task(
                _apply_task(task, decision.action),
                expected_version=expected_version,
            )
            unit.insert_review_decision(_decision_row(decision, stored))
            unit.insert_review_vote(_vote_row(decision))
            for correction in decision.corrections:
                unit.insert_field_correction(_correction_row(decision, correction))
            unit.persist_verified_annotations(
                tuple(item.as_record() for item in decision.annotations)
            )
            unit.insert_feedback_record(
                create_feedback_record(
                    stored,
                    decision,
                    claims=claims,
                    evidence_links=links,
                    conflicts=conflicts,
                ).as_record()
            )
            if decision.publish_eligible:
                unit.insert_publish_eligibility(
                    _eligibility_row(decision, stored, context.correlation_id, now)
                )
            event_type = (
                "review.context_requested"
                if decision.action is ReviewAction.REQUEST_MORE_CONTEXT
                else "review.decided"
            )
            unit.append_review_outbox(
                event_type=event_type,
                tenant_id=stored.tenant_id,
                review_task_id=stored.id,
                task_version=stored.version,
                payload=_event_payload(
                    decision, stored, now, context.correlation_id, event_type
                ),
                correlation_id=context.correlation_id,
                causation_id=stored.id,
                occurred_at=now,
            )
            unit.record_review_audit(
                {
                    "action": _audit_action(decision.action),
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


def _build_decision(
    task: ReviewTask,
    body: SubmitDecisionRequest,
    *,
    reviewer_id: str,
    claims: Sequence[Mapping[str, object]],
    evidence_links: Sequence[Mapping[str, object]],
    asset_fields: Sequence[str],
    vocabulary: ControlledVocabulary | None,
    idempotency_key: str,
    now: datetime,
) -> ReviewDecision:
    if body.action == "APPROVE":
        return create_approve_decision(
            task,
            reviewer_id=reviewer_id,
            claims=claims,
            evidence_links=evidence_links,
            idempotency_key=idempotency_key,
            now=now,
            reason=body.reason,
        )
    if body.action == "APPROVE_WITH_EDITS":
        return create_approve_with_edits_decision(
            task,
            reviewer_id=reviewer_id,
            claims=claims,
            evidence_links=evidence_links,
            corrections=tuple(item.model_dump() for item in body.corrections),
            vocabulary=vocabulary
            or ControlledVocabulary(frozenset(), frozenset(), frozenset(), frozenset()),
            asset_fields=asset_fields,
            idempotency_key=idempotency_key,
            now=now,
            reason=body.reason,
        )
    if body.action == "REJECT":
        return create_reject_decision(
            task,
            reviewer_id=reviewer_id,
            claims=claims,
            idempotency_key=idempotency_key,
            now=now,
            reason=body.reason,
        )
    return create_more_context_decision(
        task,
        reviewer_id=reviewer_id,
        claims=claims,
        idempotency_key=idempotency_key,
        now=now,
        reason=body.reason,
        missing_information=body.missing_information,
        claim_ids=body.claim_ids,
    )


def _apply_task(task: ReviewTask, action: ReviewAction) -> ReviewTask:
    if action is ReviewAction.APPROVE_WITH_EDITS:
        return task.apply_approve_with_edits()
    if action is ReviewAction.REJECT:
        return task.apply_reject()
    if action is ReviewAction.REQUEST_MORE_CONTEXT:
        return task.apply_more_context()
    return task.apply_approve()


def _audit_action(action: ReviewAction) -> str:
    if action is ReviewAction.APPROVE_WITH_EDITS:
        return "review.approve_with_edits"
    if action is ReviewAction.REJECT:
        return "review.reject"
    if action is ReviewAction.REQUEST_MORE_CONTEXT:
        return "review.request_more_context"
    return "review.approve"


def _asset_fields(unit: object, task: ReviewTask) -> tuple[str, ...]:
    getter = getattr(unit, "list_asset_field_names", None)
    if not callable(getter):
        return ()
    names = getter(task.tenant_id, task.asset_id, task.asset_version)
    return tuple(str(name) for name in names)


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
        "missing_information": decision.missing_information,
        "rejected_claim_ids": tuple(str(item) for item in decision.rejected_claim_ids),
        "annotations": tuple(item.as_record() for item in decision.annotations),
        "corrections": tuple(item.as_record() for item in decision.corrections),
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


def _correction_row(decision: ReviewDecision, correction: FieldCorrection) -> dict[str, object]:
    return {
        "id": correction.id,
        "tenant_id": decision.tenant_id,
        "decision_id": decision.id,
        **correction.as_record(),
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


def _event_payload(
    decision: ReviewDecision,
    task: ReviewTask,
    occurred_at: datetime,
    correlation_id: UUID,
    event_type: str,
) -> dict[str, object]:
    occurred = occurred_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    envelope = {
        "schema_version": "6.0",
        "producer": "data-platform-api",
        "event_id": str(uuid4()),
        "event_type": event_type,
        "tenant_id": task.tenant_id,
        "review_task_id": str(task.id),
        "task_version": task.version,
        "occurred_at": occurred,
        "correlation_id": str(correlation_id),
        "causation_id": str(task.id),
        "asset_id": str(task.asset_id),
        "asset_version": task.asset_version,
        "reviewer_id": decision.reviewer_id,
    }
    if event_type == "review.context_requested":
        return {
            **envelope,
            "proposal_id": str(task.proposal_id),
            "claim_ids": [str(item) for item in decision.rejected_claim_ids],
            "reason": decision.reason or "",
            "missing_information": decision.missing_information or "",
        }
    return {
        **envelope,
        "decision_id": str(decision.id),
        "action": decision.action.value,
        "verified_annotation_ids": [str(item) for item in decision.annotation_ids],
        "rejected_claim_ids": [str(item) for item in decision.rejected_claim_ids],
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
    corrections_raw = record.get("corrections") or ()
    corrections: list[FieldCorrection] = []
    for item in corrections_raw:  # type: ignore[union-attr]
        if not isinstance(item, dict):
            continue
        corrections.append(
            FieldCorrection(
                id=UUID(str(item.get("id") or uuid4())),
                claim_id=UUID(str(item["claim_id"])),
                field_path=str(item["field_path"]),
                old_value=str(item["old_value"]),
                new_value=str(item["new_value"]),
                reason=str(item["reason"]),
                controlled_ref=(
                    None if item.get("controlled_ref") is None else str(item.get("controlled_ref"))
                ),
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
        corrections=tuple(corrections),
        missing_information=(
            None
            if record.get("missing_information") is None
            else str(record.get("missing_information"))
        ),
        rejected_claim_ids=tuple(
            UUID(str(item)) for item in (record.get("rejected_claim_ids") or ())
        ),
    )
