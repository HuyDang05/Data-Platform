"""v6 ingest ReviewTask: 201 create and 200 idempotent replay."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v6.router import mount_layer1_v6_routes
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTaskResult
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v6.review import ReviewTaskSummary
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import (
    AssignmentStatus,
    QuorumStatus,
    ReviewTaskStatus,
)
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 22, 8, 0, tzinfo=UTC)
RUN_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PROPOSAL_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
TASK_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")


def _scratch() -> Path:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "f006-contract"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _settings() -> EnvironmentConfiguration:
    secret_root = _scratch() / "secrets"
    secret_root.mkdir(exist_ok=True)
    paths: dict[str, Path] = {}
    for name in ("operational", "crm", "token"):
        path = secret_root / name
        path.write_text(f"{name}-test-value", encoding="utf-8")
        paths[name] = path
    return EnvironmentConfiguration.model_validate(
        {
            "profile": "test",
            "environment_id": "f001-test",
            "tenant_id": "synthetic-tenant",
            "compose_project": "data-platform-f006-ingest-contract",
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


def _task() -> ReviewTask:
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
        tenant_id="synthetic-tenant",
        asset_id=ASSET_ID,
        asset_version=1,
        proposal_id=PROPOSAL_ID,
        classification_run_id=RUN_ID,
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f006-ingest-a-0001",
        created_at=NOW,
        task_id=TASK_ID,
    )


def _client(ingest: MagicMock) -> TestClient:
    app = create_app(settings=_settings(), clock=FixedClock(NOW))
    mount_layer1_v6_routes(app, ingest_review_task=ingest)
    return TestClient(app)


def _headers(idempotency_key: str = "f006-ingest-a-0001") -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key=idempotency_key),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": "steward-hr",
    }


@pytest.mark.contract
def test_ingest_returns_201_then_200_on_replay() -> None:
    task = _task()
    ingest = MagicMock()
    ingest.execute.side_effect = [
        IngestReviewTaskResult(task=task, created=True),
        IngestReviewTaskResult(task=task, created=False),
    ]
    client = _client(ingest)
    created = client.post(
        f"/api/v6/classification-runs/{RUN_ID}/review-tasks",
        headers=_headers(),
    )
    assert created.status_code == 201
    body = created.json()
    ReviewTaskSummary.model_validate(body)
    assert body["task_id"] == str(TASK_ID)
    assert body["status"] == ReviewTaskStatus.PENDING.value
    assert body["assignment_status"] == AssignmentStatus.UNASSIGNED.value
    assert body["quorum_status"] == QuorumStatus.NOT_REQUIRED.value
    replay = client.post(
        f"/api/v6/classification-runs/{RUN_ID}/review-tasks",
        headers=_headers(),
    )
    assert replay.status_code == 200
    assert replay.json()["task_id"] == str(TASK_ID)
    assert ingest.execute.call_count == 2


@pytest.mark.contract
def test_ingest_missing_run_is_404() -> None:
    ingest = MagicMock()
    ingest.execute.side_effect = ResourceNotFoundError("Classification run not found")
    client = _client(ingest)
    response = client.post(
        f"/api/v6/classification-runs/{RUN_ID}/review-tasks",
        headers=_headers(),
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
