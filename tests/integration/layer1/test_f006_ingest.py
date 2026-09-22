"""Ingest ReviewTask from terminal classification, replay, and ReviewIntake hook."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTask
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.contracts.errors import (
    ConflictError,
    Layer1V6ErrorCode,
    ResourceNotFoundError,
    ReviewContractError,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewPriority, ReviewTask, ReviewType
from data_platform.layer1.infrastructure.review.file_policy import FileReviewPolicy
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    TENANT,
    _asset,
    _Repo,
    _running,
    _Source,
    _Unit,
    _version,
)


@dataclass
class _ReviewUnit(_Unit):
    review_tasks: dict[UUID, ReviewTask] = field(default_factory=dict)
    outbox: list[dict[str, object]] = field(default_factory=list)
    assignments: list[dict[str, object]] = field(default_factory=list)
    decisions: list[dict[str, object]] = field(default_factory=list)
    votes: list[dict[str, object]] = field(default_factory=list)
    corrections: list[dict[str, object]] = field(default_factory=list)
    reverification_links: list[dict[str, object]] = field(default_factory=list)
    eligibility: list[dict[str, object]] = field(default_factory=list)
    audits: list[dict[str, object]] = field(default_factory=list)
    feedback: list[dict[str, object]] = field(default_factory=list)
    fail_audit: bool = False

    def insert_review_task(self, task: ReviewTask) -> None:
        for existing in self.review_tasks.values():
            same_key = (
                existing.tenant_id == task.tenant_id
                and existing.idempotency_key == task.idempotency_key
            )
            same_bundle = (
                existing.tenant_id == task.tenant_id
                and existing.asset_id == task.asset_id
                and existing.asset_version == task.asset_version
                and existing.input_fingerprint == task.input_fingerprint
                and existing.policy_version == task.policy_version
                and existing.primary_reason_code == task.primary_reason_code
                and existing.status
                in {
                    ReviewTaskStatus.PENDING,
                    ReviewTaskStatus.CLAIMED,
                    ReviewTaskStatus.MORE_CONTEXT,
                }
            )
            if same_key or same_bundle:
                raise ConflictError("Review task already exists")
        self.review_tasks[task.id] = task

    def find_review_task_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> ReviewTask | None:
        for task in self.review_tasks.values():
            if task.tenant_id == tenant_id and task.idempotency_key == idempotency_key:
                return task
        return None

    def find_active_review_bundle(
        self,
        tenant_id: str,
        *,
        asset_id: UUID,
        asset_version: int,
        input_fingerprint: str,
        policy_version: str,
        primary_reason_code: str,
    ) -> ReviewTask | None:
        for task in self.review_tasks.values():
            if (
                task.tenant_id == tenant_id
                and task.asset_id == asset_id
                and task.asset_version == asset_version
                and task.input_fingerprint == input_fingerprint
                and task.policy_version == policy_version
                and task.primary_reason_code == primary_reason_code
                and task.status
                in {
                    ReviewTaskStatus.PENDING,
                    ReviewTaskStatus.CLAIMED,
                    ReviewTaskStatus.MORE_CONTEXT,
                }
            ):
                return task
        return None

    def find_review_bundle(
        self,
        tenant_id: str,
        *,
        asset_id: UUID,
        asset_version: int,
        input_fingerprint: str,
        policy_version: str,
        primary_reason_code: str,
    ) -> ReviewTask | None:
        matches = [
            task
            for task in self.review_tasks.values()
            if task.tenant_id == tenant_id
            and task.asset_id == asset_id
            and task.asset_version == asset_version
            and task.input_fingerprint == input_fingerprint
            and task.policy_version == policy_version
            and task.primary_reason_code == primary_reason_code
        ]
        if not matches:
            return None
        return max(matches, key=lambda task: task.created_at)

    def append_review_outbox(self, **payload: object) -> None:
        self.outbox.append(dict(payload))

    def load_review_task(self, tenant_id: str, task_id: UUID) -> ReviewTask | None:
        task = self.review_tasks.get(task_id)
        if task is None or task.tenant_id != tenant_id:
            return None
        return task

    def persist_review_task(self, task: ReviewTask, *, expected_version: int) -> ReviewTask:
        existing = self.load_review_task(task.tenant_id, task.id)
        if existing is None:
            raise ResourceNotFoundError("Review task was not found")
        if existing.version != expected_version:
            raise ReviewContractError(
                Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT,
                "Review task version does not match",
            )
        self.review_tasks[task.id] = task
        return task

    def insert_review_assignment(self, **payload: object) -> None:
        self.assignments.append(dict(payload))

    def list_review_tasks(self, tenant_id: str) -> tuple[ReviewTask, ...]:
        return tuple(task for task in self.review_tasks.values() if task.tenant_id == tenant_id)

    def list_evidence_links(
        self, tenant_id: str, run_id: UUID
    ) -> tuple[dict[str, object], ...]:
        del tenant_id, run_id
        return tuple(dict(item) for item in self.evidence)

    def list_review_assignments(
        self, tenant_id: str, task_id: UUID
    ) -> tuple[dict[str, object], ...]:
        del tenant_id
        return tuple(item for item in self.assignments if item.get("task_id") == task_id)

    def find_review_decision_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> dict[str, object] | None:
        for item in self.decisions:
            same_actor = item.get("tenant_id") == tenant_id
            same_key = item.get("idempotency_key") == idempotency_key
            if same_actor and same_key:
                return item
        return None

    def insert_review_decision(self, payload: dict[str, object] | object) -> None:
        self.decisions.append(dict(payload))  # type: ignore[arg-type]

    def insert_review_vote(self, payload: dict[str, object] | object) -> None:
        self.votes.append(dict(payload))  # type: ignore[arg-type]

    def persist_verified_annotations(self, annotations: object) -> None:
        for item in annotations:  # type: ignore[union-attr]
            self.verified.append(dict(item))  # type: ignore[arg-type]

    def mark_verified_annotations_stale(
        self,
        tenant_id: str,
        asset_id: UUID,
        asset_version: int,
        field_paths: tuple[str, ...],
    ) -> None:
        paths = set(field_paths)
        for item in self.verified:
            path = str(
                item.get("field_name")
                or item.get("field_path")
                or item.get("target_field_path")
                or ""
            )
            same_asset = item.get("asset_id") == asset_id or item.get("asset_id") is None
            if (
                item.get("tenant_id") in {tenant_id, None}
                and same_asset
                and int(item.get("asset_version") or asset_version) == asset_version
                and path in paths
            ):
                item["status"] = "STALE"

    def insert_field_correction(self, payload: dict[str, object] | object) -> None:
        self.corrections.append(dict(payload))  # type: ignore[arg-type]

    def insert_feedback_record(self, payload: dict[str, object] | object) -> None:
        self.feedback.append(dict(payload))  # type: ignore[arg-type]

    def insert_reverification_link(self, payload: dict[str, object] | object) -> None:
        self.reverification_links.append(dict(payload))  # type: ignore[arg-type]

    def find_latest_review_decision_for_task(
        self, tenant_id: str, task_id: UUID
    ) -> dict[str, object] | None:
        matches = [
            item
            for item in self.decisions
            if item.get("tenant_id") == tenant_id and item.get("task_id") == task_id
        ]
        return None if not matches else dict(matches[-1])

    def list_asset_field_names(
        self, tenant_id: str, asset_id: UUID, asset_version: int
    ) -> tuple[str, ...]:
        del tenant_id
        version = self.versions.get((asset_id, asset_version))
        if version is None:
            return ()
        metadata = version.canonical_metadata
        fields = getattr(metadata, "fields", ())
        return tuple(str(item.name) for item in fields)

    def insert_publish_eligibility(self, payload: dict[str, object] | object) -> None:
        self.eligibility.append(dict(payload))  # type: ignore[arg-type]

    def record_review_audit(self, payload: dict[str, object] | object) -> None:
        if self.fail_audit:
            raise RuntimeError("audit failed")
        self.audits.append(dict(payload))  # type: ignore[arg-type]


def _policy() -> FileReviewPolicy:
    return FileReviewPolicy()


def _classify_pii() -> tuple[_ReviewUnit, UUID]:
    asset_id = uuid4()
    version = _version(asset_id, ("email", "phone", "full_name"))
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f006-classify-int-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="e" * 64,
    )
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
    )
    run, message = _running(asset_id, classification)
    ingest = IngestReviewTask(_Repo(unit), _policy().load(), FixedClock(NOW))
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        review_intake=ingest,
    ).execute(run, message)
    assert outcome.status == "succeeded"
    return unit, classification.id


@pytest.mark.integration
def test_review_intake_after_classify_creates_one_task() -> None:
    unit, run_id = _classify_pii()
    assert len(unit.review_tasks) == 1
    task = next(iter(unit.review_tasks.values()))
    assert task.classification_run_id == run_id
    assert task.status is ReviewTaskStatus.PENDING
    assert task.review_type in {
        ReviewType.SEMANTIC_REVIEW,
        ReviewType.SENSITIVITY_PII_REVIEW,
        ReviewType.SECURITY_REVIEW,
    }
    assert unit.outbox
    assert unit.outbox[0]["event_type"] == "review.created"


@pytest.mark.integration
def test_ingest_replay_does_not_duplicate_active_task() -> None:
    unit, run_id = _classify_pii()
    ingest = IngestReviewTask(_Repo(unit), _policy().load(), FixedClock(NOW))
    first = ingest.execute(
        TENANT, run_id, idempotency_key="f006-ingest-a-0001", correlation_id=None
    )
    second = ingest.execute(
        TENANT, run_id, idempotency_key="f006-ingest-a-0001", correlation_id=None
    )
    assert first is not None and second is not None
    assert first.created is False
    assert second.created is False
    assert first.task.id == second.task.id
    assert len(unit.review_tasks) == 1
    assert first.task.priority in {
        ReviewPriority.NORMAL,
        ReviewPriority.CRITICAL,
        ReviewPriority.HIGH,
    }
