"""E2E US1 AC-001-AC-006: routing, first-time, conflict, PII, replay, default queue."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTask
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import (
    ClassificationMode,
    ClassificationStage,
    create_classification_run,
)
from data_platform.layer1.domain.review_task import ReviewPriority, ReviewType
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
    _version,
)
from integration.layer1.test_f006_ingest import _ReviewUnit


def _ingest(unit: _ReviewUnit) -> IngestReviewTask:
    return IngestReviewTask(_Repo(unit), FileReviewPolicy().load(), FixedClock(NOW))


def _succeed(run: object) -> object:
    running = run.with_stage(ClassificationStage.RULES_RUNNING, now=NOW)  # type: ignore[union-attr]
    return running.with_stage(ClassificationStage.SUCCEEDED, now=NOW)


def _seeded_unit(
    *,
    recommendation: str,
    reason_code: str,
    claims: list[dict[str, object]] | None = None,
    conflicts: list[dict[str, object]] | None = None,
    verified: list[dict[str, object]] | None = None,
) -> tuple[_ReviewUnit, UUID]:
    asset_id = uuid4()
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f006-e2e-seed-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    terminal = _succeed(classification)
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("email",))},
        _Source(SOURCE_ID),
        classifications={classification.id: terminal},  # type: ignore[arg-type]
        claims=claims or [],
        conflicts=conflicts or [],
        verified=verified or [],
        proposals={
            classification.id: {
                "proposal_id": uuid4(),
                "tenant_id": TENANT,
                "run_id": classification.id,
                "asset_id": asset_id,
                "asset_version": 1,
                "state": "PROPOSED",
                "route_recommendation": recommendation,
                "route_reason_code": reason_code,
            }
        },
    )
    return unit, classification.id


def _run_rule_only(fields: tuple[str, ...]) -> tuple[_ReviewUnit, UUID]:
    asset_id = uuid4()
    version = _version(asset_id, fields)
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f006-e2e-ingest-0001",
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
    ExecuteClassification(
        _Repo(unit), FixedClock(NOW), review_intake=_ingest(unit)
    ).execute(run, message)
    return unit, classification.id


@pytest.mark.e2e
def test_ac001_pending_review_creates_one_task() -> None:
    unit, run_id = _run_rule_only(("email", "phone"))
    assert len(unit.review_tasks) == 1
    task = next(iter(unit.review_tasks.values()))
    assert task.classification_run_id == run_id
    assert task.asset_version == 1
    assert task.reason_codes
    assert task.claimed_by is None


@pytest.mark.e2e
def test_ac002_first_time_provisional_still_creates_task() -> None:
    unit, run_id = _seeded_unit(
        recommendation="PROVISIONAL_CANDIDATE",
        reason_code="PROVISIONAL_THRESHOLD",
    )
    result = _ingest(unit).execute(TENANT, run_id, idempotency_key=None, correlation_id=None)
    assert result is not None
    assert result.created is True
    assert result.task.review_type is ReviewType.SEMANTIC_REVIEW


@pytest.mark.e2e
def test_ac003_high_conflict_is_high_priority() -> None:
    unit, run_id = _seeded_unit(
        recommendation="PENDING_REVIEW",
        reason_code="HIGH_CONFLICT",
        conflicts=[{"severity": "HIGH"}],
    )
    result = _ingest(unit).execute(TENANT, run_id, idempotency_key=None, correlation_id=None)
    assert result is not None
    assert result.task.review_type is ReviewType.CONFLICT_REVIEW
    assert result.task.priority is ReviewPriority.HIGH


@pytest.mark.e2e
def test_ac004_restricted_or_pii_uses_sensitivity_or_security() -> None:
    unit, run_id = _seeded_unit(
        recommendation="PENDING_REVIEW",
        reason_code="RESTRICTED_OR_HIGH_RISK_PII",
        claims=[
            {
                "claim_type": "SENSITIVITY",
                "proposed_value": "RESTRICTED",
            }
        ],
    )
    result = _ingest(unit).execute(TENANT, run_id, idempotency_key=None, correlation_id=None)
    assert result is not None
    assert result.task.review_type is ReviewType.SENSITIVITY_PII_REVIEW
    assert result.task.priority is ReviewPriority.CRITICAL


@pytest.mark.e2e
def test_ac005_duplicate_event_is_idempotent() -> None:
    unit, run_id = _run_rule_only(("email",))
    ingest = _ingest(unit)
    again = ingest.execute(TENANT, run_id, idempotency_key="f006-dup-0001", correlation_id=None)
    third = ingest.execute(TENANT, run_id, idempotency_key="f006-dup-0001", correlation_id=None)
    assert again is not None and third is not None
    assert again.task.id == third.task.id
    assert len(unit.review_tasks) == 1


@pytest.mark.e2e
def test_ac006_unmapped_domain_goes_to_governance_default() -> None:
    unit, _run_id = _run_rule_only(("email",))
    task = next(iter(unit.review_tasks.values()))
    assert task.required_domain == "GOVERNANCE_DEFAULT"
    assert task.claimed_by is None
