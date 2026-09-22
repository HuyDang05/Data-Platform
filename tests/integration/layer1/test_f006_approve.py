"""Approve is atomic: decision, verified, audit, outbox; audit failure rolls back."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.v6.review import SubmitDecisionRequest
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.layer1.infrastructure.review.file_directory import FileReviewerDirectory
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    TENANT,
    _asset,
    _Repo,
    _Source,
    _version,
)
from integration.layer1.test_f006_ingest import _ReviewUnit


class _SnapshotRepo:
    def __init__(self, unit: _ReviewUnit) -> None:
        self.unit = unit

    @contextmanager
    def transaction(self) -> Iterator[_ReviewUnit]:
        tasks = dict(self.unit.review_tasks)
        decisions = list(self.unit.decisions)
        votes = list(self.unit.votes)
        verified = list(self.unit.verified)
        eligibility = list(self.unit.eligibility)
        audits = list(self.unit.audits)
        outbox = list(self.unit.outbox)
        feedback = list(self.unit.feedback)
        try:
            yield self.unit
        except Exception:
            self.unit.review_tasks = tasks
            self.unit.decisions = decisions
            self.unit.votes = votes
            self.unit.verified = verified
            self.unit.eligibility = eligibility
            self.unit.audits = audits
            self.unit.outbox = outbox
            self.unit.feedback = feedback
            raise


def _context(actor: str = "steward-hr") -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
    )


def _seed(unit: _ReviewUnit) -> UUID:
    policy = load_review_policy(
        {
            "policy_version": "review-policy-f006-v1",
            "first_time_verification": True,
            "standard_required_approval_count": 1,
            "restricted_required_approval_count": 1,
            "claim_required_before_decide": True,
            "default_sla_hours": 48,
            "due_soon_hours": 4,
            "unmapped_domain_queue": "GOVERNANCE_DEFAULT",
            "no_auto_approve": True,
        }
    )
    plan = plan_review_intake(
        policy,
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain="HR",
    )
    asset_id = next(iter(unit.assets))
    task = build_review_task(
        policy=policy,
        plan=plan,
        tenant_id=TENANT,
        asset_id=asset_id,
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f006-approve-int-0001",
        created_at=NOW,
    )
    unit.insert_review_task(task)
    claim_id = uuid4()
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": "payroll",
            "target_field_path": "purpose",
            "verification_status": "PROPOSED",
        }
    )
    unit.evidence.append({"claim_id": claim_id, "evidence_id": "dict-1", "evidence_kind": "RULE"})
    unit.proposals[task.classification_run_id] = {
        "proposal_id": task.proposal_id,
        "run_id": task.classification_run_id,
        "state": "PENDING_REVIEW",
        "summary_confidence": 0.78,
    }
    return task.id


@pytest.mark.integration
def test_approve_writes_decision_verified_audit_and_outbox() -> None:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose",))},
        _Source(SOURCE_ID),
    )
    task_id = _seed(unit)
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    snapshot = dict(unit.proposals[claimed.classification_run_id])
    result = SubmitReviewDecision(_Repo(unit), directory, clock).execute(
        task_id,
        SubmitDecisionRequest(action="APPROVE"),
        expected_version=claimed.version,
        idempotency_key="approve-idem-0001",
        context=_context(),
    )
    assert result.created is True
    assert result.task.status is ReviewTaskStatus.APPROVED
    assert unit.decisions
    assert unit.votes
    assert unit.verified
    assert unit.audits
    assert any(item["event_type"] == "review.decided" for item in unit.outbox)
    assert unit.eligibility
    assert unit.proposals[claimed.classification_run_id] == snapshot
    listed = unit.list_verified_annotations(TENANT, claimed.asset_id, 1)
    assert listed[0]["verified_value"] == "payroll"


@pytest.mark.integration
def test_audit_failure_rolls_back_approve() -> None:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose",))},
        _Source(SOURCE_ID),
    )
    task_id = _seed(unit)
    clock = FixedClock(NOW)
    directory = FileReviewerDirectory()
    claimed = ClaimReviewTask(_Repo(unit), directory, clock).execute(
        task_id, expected_version=1, context=_context()
    )
    unit.fail_audit = True
    with pytest.raises(RuntimeError, match="audit failed"):
        SubmitReviewDecision(_SnapshotRepo(unit), directory, clock).execute(
            task_id,
            SubmitDecisionRequest(action="APPROVE"),
            expected_version=claimed.version,
            idempotency_key="approve-idem-fail",
            context=_context(),
        )
    assert unit.review_tasks[task_id].status is ReviewTaskStatus.CLAIMED
    assert unit.decisions == []
    assert unit.verified == []
    assert not any(item.get("event_type") == "review.decided" for item in unit.outbox)


@pytest.mark.integration
def test_post_decision_requires_if_match_and_idempotency() -> None:
    from pathlib import Path
    from unittest.mock import MagicMock

    from fastapi.testclient import TestClient

    from data_platform.foundation.api.app import create_app
    from data_platform.foundation.infrastructure.configuration.settings import (
        EnvironmentConfiguration,
    )
    from data_platform.layer1.api.v6.router import mount_layer1_v6_routes
    from data_platform.layer1.application.use_cases.submit_review_decision import (
        SubmitDecisionResult,
    )
    from data_platform.layer1.contracts.v6.review import ReviewDecisionView
    from data_platform.layer1.domain.review_decision import create_approve_decision
    from integration.layer1.support import layer1_headers

    task = _task_for_http()
    claimed = task.apply_claim("steward-hr", now=NOW)
    decision = create_approve_decision(
        claimed,
        reviewer_id="steward-hr",
        claims=(
            {
                "claim_id": uuid4(),
                "claim_type": "PURPOSE",
                "proposed_value": "payroll",
            },
        ),
        evidence_links=(),
        idempotency_key="http-approve-0001",
        now=NOW,
    )
    submit = MagicMock()
    submit.execute.return_value = SubmitDecisionResult(
        decision=decision, task=claimed.apply_approve(), created=True
    )
    root = Path(__file__).resolve().parents[2] / "artifacts" / "f006-contract"
    secret_root = root / "secrets"
    secret_root.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for name in ("operational", "crm", "token"):
        path = secret_root / name
        path.write_text(f"{name}-test-value", encoding="utf-8")
        paths[name] = path
    settings = EnvironmentConfiguration.model_validate(
        {
            "profile": "test",
            "environment_id": "f001-test",
            "tenant_id": "synthetic-tenant",
            "compose_project": "data-platform-f006-approve",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform",
            },
            "crm_identity": {"host": "crm-db", "port": 5432, "database": "crm_dev"},
            "operational_user": "platform_app",
            "crm_user": "crm_reader",
            "secret_root": secret_root,
            "operational_password_file": paths["operational"],
            "crm_password_file": paths["crm"],
            "dev_token_file": paths["token"],
            "broker_url": "redis://redis:6379/0",
        }
    )
    app = create_app(settings=settings, clock=FixedClock(NOW))
    mount_layer1_v6_routes(app, submit_review_decision=submit)
    response = TestClient(app).post(
        f"/api/v6/review-tasks/{claimed.id}/decisions",
        headers={
            **layer1_headers(),
            "Authorization": "Bearer token-test-value",
            "X-Actor-ID": "steward-hr",
            "If-Match": "2",
            "Idempotency-Key": "http-approve-0001",
        },
        json={"schema_version": "6.0", "action": "APPROVE"},
    )
    assert response.status_code == 201
    ReviewDecisionView.model_validate(response.json())
    assert response.json()["proposal_unchanged"] is True
    submit.execute.assert_called_once()


def _task_for_http() -> ReviewTask:
    policy = load_review_policy(
        {
            "policy_version": "review-policy-f006-v1",
            "first_time_verification": True,
            "standard_required_approval_count": 1,
            "restricted_required_approval_count": 1,
            "claim_required_before_decide": True,
            "default_sla_hours": 48,
            "due_soon_hours": 4,
            "unmapped_domain_queue": "GOVERNANCE_DEFAULT",
            "no_auto_approve": True,
        }
    )
    plan = plan_review_intake(
        policy,
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain="HR",
    )
    return build_review_task(
        policy=policy,
        plan=plan,
        tenant_id=TENANT,
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f006-approve-http-0001",
        created_at=NOW,
    )
