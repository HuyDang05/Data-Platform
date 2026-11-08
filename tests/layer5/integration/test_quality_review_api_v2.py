from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from data_platform.layer2.quality_review.public.v1 import ReviewTaskV1
from data_platform.layer2.quality_review.public.v1.common import ExactRefV1
from data_platform.layer5.management_gateway.api import create_layer2_quality_v2_router
from data_platform.layer5.management_gateway.api_v2 import TrustedPrincipal
from data_platform.layer5.management_gateway.layer2_quality_runtime import Layer2QualityRuntime

TASK_ID = UUID("00000000-0000-0000-0000-000000000008")
ZERO = "0" * 64


def _task() -> ReviewTaskV1:
    ref = ExactRefV1(id="target", version=1, checksum=ZERO)
    return ReviewTaskV1(
        task_id=TASK_ID,
        requirement_ref=ExactRefV1(id="requirement", version=1, checksum=ZERO),
        task_version=1,
        state="OPEN",
        target_ref=ref,
        assigned_role="REVIEWER",
        due_at=datetime.now(UTC) + timedelta(hours=1),
        evidence_package_ref=ExactRefV1(id="evidence", version=1, checksum=ZERO),
        allowed_actions=("APPROVE", "EDIT", "REJECT", "REWORK"),
    )


def _client(principal: TrustedPrincipal | None) -> TestClient:
    app = FastAPI()
    runtime = Layer2QualityRuntime.for_test()
    runtime.tasks[("org-a", str(TASK_ID))] = _task()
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


def test_claim_renew_release_and_decision_statuses() -> None:
    client = _client(_principal())
    body = {"organization_id": "org-a", "expected_task_version": 1, "lease_id": "lease"}
    for operation, state in (("claim", "CLAIMED"), ("renew", "CLAIMED"), ("release", "OPEN")):
        response = client.post(
            f"/api/management/v2/layer2/review-tasks/{TASK_ID}/{operation}", json=body
        )
        assert response.status_code == 200
        assert response.json()["state"] == state
    decision = client.post(
        f"/api/management/v2/layer2/review-tasks/{TASK_ID}/decisions",
        headers={"Idempotency-Key": "decision-1"},
        json={**body, "action": "APPROVE", "reason_code": "VALID"},
    )
    assert decision.status_code == 202
    assert decision.json()["effect_state"] == "PENDING"


def test_unverified_header_identity_fails_and_cross_tenant_is_not_disclosed() -> None:
    body = {"organization_id": "org-a", "expected_task_version": 1}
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


def test_reconcile_requires_idempotency_and_returns_accepted() -> None:
    client = _client(_principal())
    url = f"/api/management/v2/layer2/publication-intents/{'1' * 64}/reconcile"
    assert client.post(url, json={"organization_id": "org-a"}).status_code == 422
    response = client.post(
        url,
        headers={"Idempotency-Key": "reconcile-1"},
        json={"organization_id": "org-a"},
    )
    assert response.status_code == 202
