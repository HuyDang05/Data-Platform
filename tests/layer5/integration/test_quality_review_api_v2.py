from datetime import UTC, datetime, timedelta
from typing import cast

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from data_platform.layer2.quality_review.domain.reviews import ReviewTask
from data_platform.layer2.quality_review.infrastructure.db import InMemoryUnitOfWork
from data_platform.layer2.quality_review.ports.persistence import UnitOfWork
from data_platform.layer5.management_gateway.api import create_layer2_quality_v2_router
from data_platform.layer5.management_gateway.api_v2 import TrustedPrincipal
from data_platform.layer5.management_gateway.layer2_quality_runtime import Layer2QualityRuntime

TASK_ID = "00000000-0000-0000-0000-000000000008"
ZERO = "0" * 64


def _task() -> ReviewTask:
    return ReviewTask(
        task_id=TASK_ID,
        target_id="target",
        target_version=1,
        generation=1,
        required_role="REVIEWER",
        due_at=datetime.now(UTC) + timedelta(hours=1),
    )


def _client(principal: TrustedPrincipal | None) -> TestClient:
    app = FastAPI()
    uow = InMemoryUnitOfWork()

    def create_uow() -> UnitOfWork:
        return cast(UnitOfWork, uow)

    runtime = Layer2QualityRuntime(create_uow, test_mode=True)
    uow.quality_review.tasks[("org-a", TASK_ID)] = _task()
    app.state.layer2_quality_runtime = runtime

    @app.middleware("http")
    async def install_identity(request: Request, call_next: object) -> object:
        if principal is not None:
            request.state.verified_principal = principal
        return await call_next(request)  # type: ignore[operator]

    app.include_router(create_layer2_quality_v2_router())
    return TestClient(app)


def _principal(org: str = "org-a") -> TrustedPrincipal:
    return TrustedPrincipal(
        "reviewer",
        org,
        frozenset({"REVIEWER", "OPERATOR"}),
        frozenset({"quality:review", "quality:read", "publication:write", "publication:revoke"}),
    )


def test_session_projects_only_server_installed_authority() -> None:
    response = _client(_principal()).get(
        "/api/management/v2/layer2/session",
        headers={"X-Principal-ID": "forged", "X-Roles": "DATA_STEWARD"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "principal_id": "reviewer",
        "organization_id": "org-a",
        "roles": ["OPERATOR", "REVIEWER"],
        "scopes": ["publication:revoke", "publication:write", "quality:read", "quality:review"],
    }


def test_claim_renew_release_and_decision_statuses() -> None:
    client = _client(_principal())
    body = {"organization_id": "org-a", "lease_id": "lease"}
    for operation, version, state in (
        ("claim", 1, "CLAIMED"),
        ("renew", 2, "CLAIMED"),
        ("release", 3, "OPEN"),
    ):
        response = client.post(
            f"/api/management/v2/layer2/review-tasks/{TASK_ID}/{operation}",
            json={**body, "expected_task_version": version},
        )
        assert response.status_code == 200
        assert response.json()["state"] == state
        assert response.json()["version"] == version + 1
    claimed = client.post(
        f"/api/management/v2/layer2/review-tasks/{TASK_ID}/claim",
        json={**body, "expected_task_version": 4},
    )
    assert claimed.status_code == 200
    decision = client.post(
        f"/api/management/v2/layer2/review-tasks/{TASK_ID}/decisions",
        headers={"Idempotency-Key": "decision-1"},
        json={
            **body,
            "expected_task_version": 5,
            "expected_target_version": 1,
            "expected_generation": 1,
            "input_binding_hash": ZERO,
            "action": "APPROVE",
            "reason_code": "VALID",
        },
    )
    assert decision.status_code == 202
    assert decision.json()["task_state"] == "APPROVED"
    assert decision.json()["effect_state"] == "PENDING"


def test_unverified_header_identity_fails_and_cross_tenant_is_not_disclosed() -> None:
    body = {"organization_id": "org-a", "expected_task_version": 1, "lease_id": "lease"}
    untrusted = _client(None).post(
        f"/api/management/v2/layer2/review-tasks/{TASK_ID}/claim",
        headers={"X-Principal-ID": "forged", "X-Organization-ID": "org-a"},
        json=body,
    )
    assert untrusted.status_code == 401
    hidden = _client(_principal("org-b")).post(
        f"/api/management/v2/layer2/review-tasks/{TASK_ID}/claim", json=body
    )
    assert hidden.status_code == 404


def test_reconcile_requires_complete_command_and_never_returns_false_acceptance() -> None:
    client = _client(_principal())
    url = f"/api/management/v2/layer2/publication-intents/{'1' * 64}/reconcile"
    assert client.post(url, json={"organization_id": "org-a"}).status_code == 422
    response = client.post(
        url,
        headers={"Idempotency-Key": "reconcile-1"},
        json={"organization_id": "org-a", "active_generation": 1, "cancelled": False},
    )
    assert response.status_code == 503


def test_revoke_requires_server_owned_steward_role_and_real_publication_runtime() -> None:
    url = "/api/management/v2/layer2/manifests/manifest-1/revoke"
    body = {
        "organization_id": "org-a",
        "expected_manifest_version": 1,
        "reason_code": "SECURITY_INCIDENT",
        "incident_ref": "incident-1",
    }
    denied = _client(_principal()).post(url, headers={"Idempotency-Key": "revoke-1"}, json=body)
    assert denied.status_code == 403
    steward = TrustedPrincipal(
        "steward",
        "org-a",
        frozenset({"DATA_STEWARD"}),
        frozenset({"publication:revoke"}),
    )
    unavailable = _client(steward).post(url, headers={"Idempotency-Key": "revoke-1"}, json=body)
    assert unavailable.status_code == 503
