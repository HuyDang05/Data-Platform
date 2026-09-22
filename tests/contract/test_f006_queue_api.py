"""v6 queue list/claim/reassign with If-Match."""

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
from data_platform.layer1.contracts.errors import (
    Layer1V6ErrorCode,
    ResourceNotFoundError,
    ReviewContractError,
)
from data_platform.layer1.contracts.v6.review import ReviewTaskSummary
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 22, 8, 0, tzinfo=UTC)
TASK_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
RUN_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PROPOSAL_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")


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
            "compose_project": "data-platform-f006-queue-contract",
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
        idempotency_key="f006-queue-0001",
        created_at=NOW,
        task_id=TASK_ID,
    )


def _client(
    *,
    listing: MagicMock | None = None,
    claim: MagicMock | None = None,
    reassign: MagicMock | None = None,
) -> TestClient:
    app = create_app(settings=_settings(), clock=FixedClock(NOW))
    mount_layer1_v6_routes(
        app,
        list_review_queue=listing or MagicMock(),
        claim_review_task=claim or MagicMock(),
        reassign_review_task=reassign or MagicMock(),
    )
    return TestClient(app)


def _headers(actor: str = "steward-hr") -> dict[str, str]:
    return {
        **layer1_headers(),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": actor,
    }


@pytest.mark.contract
def test_list_queue_returns_visible_summaries() -> None:
    listing = MagicMock()
    listing.execute.return_value = (_task(),)
    client = _client(listing=listing)
    response = client.get("/api/v6/review-tasks", headers=_headers())
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    ReviewTaskSummary.model_validate(body[0])
    listing.execute.assert_called_once()


@pytest.mark.contract
def test_claim_uses_if_match_and_returns_claimed_task() -> None:
    claim = MagicMock()
    claimed = _task().apply_claim("steward-hr", now=NOW)
    claim.execute.return_value = claimed
    client = _client(claim=claim)
    response = client.post(
        f"/api/v6/review-tasks/{TASK_ID}/claim",
        headers={**_headers(), "If-Match": "1"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == ReviewTaskStatus.CLAIMED.value
    assert response.json()["claimed_by"] == "steward-hr"
    claim.execute.assert_called_once()


@pytest.mark.contract
def test_claim_version_conflict_is_409() -> None:
    claim = MagicMock()
    claim.execute.side_effect = ReviewContractError(
        Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT, "Review task version does not match"
    )
    client = _client(claim=claim)
    response = client.post(
        f"/api/v6/review-tasks/{TASK_ID}/claim",
        headers={**_headers("steward-b"), "If-Match": "1"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "REVIEW_VERSION_CONFLICT"


@pytest.mark.contract
def test_reassign_requires_if_match() -> None:
    reassign = MagicMock()
    reassign.execute.return_value = _task().apply_reassign("steward-b", now=NOW)
    client = _client(reassign=reassign)
    response = client.post(
        f"/api/v6/review-tasks/{TASK_ID}/reassign",
        headers={**_headers("admin-platform"), "If-Match": "1"},
        json={"to_actor_id": "steward-b", "reason": "coverage"},
    )
    assert response.status_code == 200
    assert response.json()["claimed_by"] == "steward-b"


@pytest.mark.contract
def test_claim_missing_task_is_404() -> None:
    claim = MagicMock()
    claim.execute.side_effect = ResourceNotFoundError("Review task was not found")
    client = _client(claim=claim)
    response = client.post(
        f"/api/v6/review-tasks/{TASK_ID}/claim",
        headers={**_headers(), "If-Match": "1"},
    )
    assert response.status_code == 404
