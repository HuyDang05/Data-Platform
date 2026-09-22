"""Idempotent ReviewTask ingest from a terminal F005 classification run."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import (
    ConflictError,
    Layer1V6ErrorCode,
    ResourceNotFoundError,
    ReviewContractError,
)
from data_platform.layer1.domain.classification import ClassificationStage
from data_platform.layer1.domain.review_decision import ReverificationLink
from data_platform.layer1.domain.review_policy import (
    ReviewPolicy,
    build_review_task,
    domain_from_claims,
    fingerprint_evidence,
    high_conflict_from_reports,
    natural_review_idempotency_key,
    plan_review_intake,
    restricted_or_pii_from_claims,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus, is_terminal
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.kernel.clock import Clock

_TERMINAL = {
    ClassificationStage.SUCCEEDED,
    ClassificationStage.PARTIAL_SUCCESS,
    ClassificationStage.BLOCKED,
    ClassificationStage.NEEDS_MORE_CONTEXT,
}


@dataclass(frozen=True, slots=True)
class IngestReviewTaskResult:
    task: ReviewTask
    created: bool


class IngestReviewTask:
    def __init__(
        self,
        repository: CatalogRepository,
        policy: ReviewPolicy,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._policy = policy
        self._clock = clock

    def ingest_classification(self, tenant_id: str, run_id: UUID) -> UUID | None:
        result = self.execute(tenant_id, run_id, idempotency_key=None, correlation_id=None)
        return None if result is None else result.task.id

    def execute(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        idempotency_key: str | None,
        correlation_id: UUID | None,
    ) -> IngestReviewTaskResult | None:
        now = self._clock.now()
        try:
            with self._repository.transaction() as unit:
                return self._ingest_in_unit(
                    unit,
                    tenant_id,
                    run_id,
                    idempotency_key=idempotency_key,
                    correlation_id=correlation_id,
                    now=now,
                )
        except ConflictError:
            with self._repository.transaction() as unit:
                classification = unit.load_classification_run(tenant_id, run_id)
                proposal = unit.load_annotation_proposal(tenant_id, run_id)
                if classification is None or proposal is None:
                    raise ResourceNotFoundError("Classification run not found") from None
                raced = _existing_task(
                    unit,
                    tenant_id=tenant_id,
                    idempotency_key=idempotency_key
                    or natural_review_idempotency_key(
                        tenant_id=tenant_id,
                        asset_id=classification.asset_id,
                        asset_version=classification.asset_version,
                        input_fingerprint=classification.input_fingerprint,
                        policy_version=self._policy.policy_version,
                        primary_reason_code=str(proposal["route_reason_code"]),
                    ),
                    asset_id=classification.asset_id,
                    asset_version=classification.asset_version,
                    input_fingerprint=classification.input_fingerprint,
                    policy_version=self._policy.policy_version,
                    primary_reason_code=str(proposal["route_reason_code"]),
                )
                if raced is None:
                    raise
                return IngestReviewTaskResult(task=raced, created=False)

    def _ingest_in_unit(
        self,
        unit: object,
        tenant_id: str,
        run_id: UUID,
        *,
        idempotency_key: str | None,
        correlation_id: UUID | None,
        now: datetime,
    ) -> IngestReviewTaskResult | None:
        classification = unit.load_classification_run(tenant_id, run_id)  # type: ignore[attr-defined]
        proposal = unit.load_annotation_proposal(tenant_id, run_id)  # type: ignore[attr-defined]
        if classification is None or proposal is None:
            raise ResourceNotFoundError("Classification run not found")
        if classification.stage not in _TERMINAL:
            raise ReviewContractError(
                Layer1V6ErrorCode.INVALID_REVIEW_ACTION,
                "Classification run is not ready for review ingest",
            )
        claims = tuple(unit.list_semantic_claims(tenant_id, run_id))  # type: ignore[attr-defined]
        conflicts = tuple(unit.list_conflict_reports(tenant_id, run_id))  # type: ignore[attr-defined]
        evidence = tuple(unit.list_evidence_links(tenant_id, run_id))  # type: ignore[attr-defined]
        verified = tuple(
            unit.list_verified_annotations(  # type: ignore[attr-defined]
                tenant_id, classification.asset_id, classification.asset_version
            )
        )
        recommendation = str(proposal["route_recommendation"])
        reason_code = str(proposal["route_reason_code"])
        high_conflict = high_conflict_from_reports(conflicts) or reason_code == "HIGH_CONFLICT"
        same_input = _task_for_input(
            unit,
            tenant_id=tenant_id,
            asset_id=classification.asset_id,
            asset_version=classification.asset_version,
            input_fingerprint=classification.input_fingerprint,
            policy_version=self._policy.policy_version,
        )
        if same_input is not None:
            if is_terminal(same_input.status):
                _record_late_intake(unit, same_input, classification.id, now)
            return IngestReviewTaskResult(task=same_input, created=False)
        if verified and not high_conflict:
            reason_code = "STALE_VERIFIED"
        plan = plan_review_intake(
            self._policy,
            recommendation=recommendation,
            reason_code=reason_code,
            high_conflict=high_conflict,
            restricted_or_pii=restricted_or_pii_from_claims(claims)
            or reason_code in {"RESTRICTED_OR_HIGH_RISK_PII", "SAFETY_CHECK_FAILED"},
            first_time=not verified,
            known_domain=domain_from_claims(claims),
        )
        if not plan.create_task:
            return None
        natural_key = natural_review_idempotency_key(
            tenant_id=tenant_id,
            asset_id=classification.asset_id,
            asset_version=classification.asset_version,
            input_fingerprint=classification.input_fingerprint,
            policy_version=self._policy.policy_version,
            primary_reason_code=reason_code,
        )
        stored_key = idempotency_key or natural_key
        existing = _existing_task(
            unit,
            tenant_id=tenant_id,
            idempotency_key=stored_key,
            asset_id=classification.asset_id,
            asset_version=classification.asset_version,
            input_fingerprint=classification.input_fingerprint,
            policy_version=self._policy.policy_version,
            primary_reason_code=reason_code,
        )
        if existing is not None:
            if is_terminal(existing.status):
                _record_late_intake(unit, existing, classification.id, now)
            return IngestReviewTaskResult(task=existing, created=False)
        task = build_review_task(
            policy=self._policy,
            plan=plan,
            tenant_id=tenant_id,
            asset_id=classification.asset_id,
            asset_version=classification.asset_version,
            proposal_id=UUID(str(proposal["proposal_id"])),
            classification_run_id=classification.id,
            input_fingerprint=classification.input_fingerprint,
            evidence_fingerprint=fingerprint_evidence(evidence),
            reason_codes=(reason_code,),
            correlation_id=correlation_id or classification.id,
            idempotency_key=stored_key,
            created_at=now,
            causation_id=classification.id,
        )
        unit.insert_review_task(task)  # type: ignore[attr-defined]
        prior = _prior_review_task(
            unit,
            tenant_id=tenant_id,
            asset_id=classification.asset_id,
            asset_version=classification.asset_version,
            new_run_id=classification.id,
        )
        _stale_active_siblings(
            unit,
            tenant_id=tenant_id,
            asset_id=classification.asset_id,
            asset_version=classification.asset_version,
            new_run_id=classification.id,
        )
        if verified:
            _mark_impacted_verified(unit, verified, claims)
        if prior is not None:
            previous_decision = _latest_decision(unit, tenant_id, prior.id)
            unit.insert_reverification_link(  # type: ignore[attr-defined]
                ReverificationLink(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    previous_task_id=prior.id,
                    previous_decision_id=(
                        None if previous_decision is None else UUID(str(previous_decision["id"]))
                    ),
                    new_task_id=task.id,
                    created_at=now,
                ).as_record()
            )
        unit.append_review_outbox(  # type: ignore[attr-defined]
            event_type="review.created",
            tenant_id=tenant_id,
            review_task_id=task.id,
            task_version=task.version,
            payload=_created_payload(task, now),
            correlation_id=task.correlation_id,
            causation_id=task.causation_id,
            occurred_at=now,
        )
        return IngestReviewTaskResult(task=task, created=True)


def _task_for_input(
    unit: object,
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    input_fingerprint: str,
    policy_version: str,
) -> ReviewTask | None:
    listing = getattr(unit, "list_review_tasks", None)
    if not callable(listing):
        return None
    matches = [
        task
        for task in listing(tenant_id)
        if task.asset_id == asset_id
        and task.asset_version == asset_version
        and task.input_fingerprint == input_fingerprint
        and task.policy_version == policy_version
    ]
    if not matches:
        return None
    return max(matches, key=lambda task: task.created_at)


def _existing_task(
    unit: object,
    *,
    tenant_id: str,
    idempotency_key: str,
    asset_id: UUID,
    asset_version: int,
    input_fingerprint: str,
    policy_version: str,
    primary_reason_code: str,
) -> ReviewTask | None:
    by_key = unit.find_review_task_by_idempotency(tenant_id, idempotency_key)  # type: ignore[attr-defined]
    if by_key is not None:
        return by_key
    finder = getattr(unit, "find_review_bundle", None)
    if callable(finder):
        bundled = finder(
            tenant_id,
            asset_id=asset_id,
            asset_version=asset_version,
            input_fingerprint=input_fingerprint,
            policy_version=policy_version,
            primary_reason_code=primary_reason_code,
        )
        if bundled is not None:
            return bundled
    return unit.find_active_review_bundle(  # type: ignore[attr-defined]
        tenant_id,
        asset_id=asset_id,
        asset_version=asset_version,
        input_fingerprint=input_fingerprint,
        policy_version=policy_version,
        primary_reason_code=primary_reason_code,
    )


def _record_late_intake(
    unit: object, task: ReviewTask, classification_run_id: UUID, now: datetime
) -> None:
    recorder = getattr(unit, "record_review_audit", None)
    if callable(recorder):
        recorder(
            {
                "action": "review.intake_late",
                "target_type": "review_task",
                "target_id": task.id,
                "result": "ignored",
                "actor_id": "classification-callback",
                "occurred_at": now,
                "classification_run_id": classification_run_id,
            }
        )
    unit.append_review_outbox(  # type: ignore[attr-defined]
        event_type="review.intake_ignored",
        tenant_id=task.tenant_id,
        review_task_id=task.id,
        task_version=task.version,
        payload={
            "schema_version": "6.0",
            "producer": "data-platform-api",
            "event_id": str(uuid4()),
            "event_type": "review.intake_ignored",
            "tenant_id": task.tenant_id,
            "review_task_id": str(task.id),
            "task_version": task.version,
            "occurred_at": now.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            "correlation_id": str(task.correlation_id),
            "classification_run_id": str(classification_run_id),
            "reason": "late_callback_after_terminal",
        },
        correlation_id=task.correlation_id,
        causation_id=task.id,
        occurred_at=now,
    )


def _created_payload(task: ReviewTask, occurred_at: datetime) -> dict[str, object]:
    occurred = occurred_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    sla = task.sla_due_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return {
        "schema_version": "6.0",
        "producer": "data-platform-api",
        "event_id": str(uuid4()),
        "event_type": "review.created",
        "tenant_id": task.tenant_id,
        "review_task_id": str(task.id),
        "task_version": task.version,
        "occurred_at": occurred,
        "correlation_id": str(task.correlation_id),
        "causation_id": None if task.causation_id is None else str(task.causation_id),
        "asset_id": str(task.asset_id),
        "asset_version": task.asset_version,
        "proposal_id": str(task.proposal_id),
        "proposal_ids": [str(task.proposal_id)],
        "review_type": task.review_type.value,
        "priority": task.priority.value,
        "sla_due_at": sla,
    }


_CHAINABLE = frozenset(
    {
        ReviewTaskStatus.MORE_CONTEXT,
        ReviewTaskStatus.REJECTED,
        ReviewTaskStatus.APPROVED,
        ReviewTaskStatus.APPROVED_WITH_EDITS,
    }
)
_ACTIVE = frozenset(
    {
        ReviewTaskStatus.PENDING,
        ReviewTaskStatus.CLAIMED,
        ReviewTaskStatus.MORE_CONTEXT,
    }
)


def _stale_active_siblings(
    unit: object,
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    new_run_id: UUID,
) -> None:
    listing = getattr(unit, "list_review_tasks", None)
    persist = getattr(unit, "persist_review_task", None)
    if not callable(listing) or not callable(persist):
        return
    for prior in listing(tenant_id):
        if (
            prior.asset_id == asset_id
            and prior.asset_version == asset_version
            and prior.classification_run_id != new_run_id
            and prior.status in _ACTIVE
        ):
            persist(prior.apply_stale(), expected_version=prior.version)


def _mark_impacted_verified(
    unit: object,
    verified: tuple[object, ...],
    claims: tuple[object, ...],
) -> None:
    marker = getattr(unit, "mark_verified_annotations_stale", None)
    if not callable(marker) or not verified:
        return
    claim_paths = {
        str(
            item.get("target_field_path")  # type: ignore[union-attr]
            or item.get("field_path")
            or item.get("field_name")
            or ""
        )
        for item in claims
        if isinstance(item, dict)
    }
    claim_paths.discard("")
    if not claim_paths:
        return
    first = verified[0]
    if not isinstance(first, dict):
        return
    marker(
        str(first["tenant_id"]),
        first["asset_id"],
        int(first["asset_version"]),
        tuple(sorted(claim_paths)),
    )


def _prior_review_task(
    unit: object,
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    new_run_id: UUID,
) -> ReviewTask | None:
    listing = getattr(unit, "list_review_tasks", None)
    if not callable(listing):
        return None
    candidates = [
        task
        for task in listing(tenant_id)
        if task.asset_id == asset_id
        and task.asset_version == asset_version
        and task.classification_run_id != new_run_id
        and task.status in _CHAINABLE
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda task: task.created_at)


def _latest_decision(unit: object, tenant_id: str, task_id: UUID) -> dict[str, object] | None:
    finder = getattr(unit, "find_latest_review_decision_for_task", None)
    if callable(finder):
        record = finder(tenant_id, task_id)
        return None if record is None else dict(record)
    decisions = getattr(unit, "decisions", ())
    matches = [
        dict(item)
        for item in decisions
        if item.get("tenant_id") == tenant_id and item.get("task_id") == task_id
    ]
    if not matches:
        return None
    return matches[-1]
