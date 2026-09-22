"""Tenant concealment, immutable proposals, and restricted outbox payloads for F006."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v6.router import mount_layer1_v6_routes
from data_platform.layer1.contracts.v6.review import FieldCorrectionInput, SubmitDecisionRequest
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import ALTERNATE_TENANT_ID, layer1_headers
from integration.layer1.test_f006_approve_edits import (
    NOW,
    PURPOSE_NEW,
    PURPOSE_REASON,
    TENANT,
    _context,
    _submit,
)

TASK_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
_FORBIDDEN_OUTBOX = ("password", "excerpt", "api_key", "Authorization", "Bearer")


def _scratch() -> Path:
    root = Path(__file__).resolve().parents[1] / "artifacts" / "f006-security"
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
            "compose_project": "data-platform-f006-security",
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


def _client(*, getter: MagicMock) -> TestClient:
    app = create_app(settings=cast(Any, _settings()), clock=FixedClock(NOW))
    mount_layer1_v6_routes(app, get_decision_package=getter)
    return TestClient(app)


@pytest.mark.security
def test_cross_tenant_review_package_is_concealed_before_query_execution() -> None:
    getter = MagicMock()
    client = _client(getter=getter)
    headers = {
        **layer1_headers(tenant_id=ALTERNATE_TENANT_ID),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": "steward-hr",
    }
    response = client.get(f"/api/v6/review-tasks/{TASK_ID}", headers=headers)
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    getter.execute.assert_not_called()


@pytest.mark.security
def test_decide_leaves_proposal_row_immutable() -> None:
    unit, task_id, submit, _, _ = _submit()
    claimed = unit.load_review_task(TENANT, task_id)
    assert claimed is not None
    snapshot = dict(unit.proposals[claimed.classification_run_id])
    claim_id = UUID(str(unit.claims[0]["claim_id"]))
    result = submit.execute(
        task_id,
        SubmitDecisionRequest(
            action="APPROVE_WITH_EDITS",
            reason="Bổ sung purpose",
            corrections=(
                FieldCorrectionInput(
                    claim_id=claim_id,
                    field_path="purpose",
                    new_value=PURPOSE_NEW,
                    reason=PURPOSE_REASON,
                ),
            ),
        ),
        expected_version=claimed.version,
        idempotency_key="f006-sec-idem-0001",
        context=_context(),
    )
    assert result.decision.proposal_unchanged is True
    assert unit.proposals[claimed.classification_run_id] == snapshot


@pytest.mark.security
def test_review_outbox_payload_omits_secrets_and_raw_excerpts() -> None:
    unit, task_id, submit, _, _ = _submit()
    claimed = unit.load_review_task(TENANT, task_id)
    assert claimed is not None
    claim_id = UUID(str(unit.claims[0]["claim_id"]))
    submit.execute(
        task_id,
        SubmitDecisionRequest(
            action="APPROVE_WITH_EDITS",
            reason="Bổ sung purpose",
            corrections=(
                FieldCorrectionInput(
                    claim_id=claim_id,
                    field_path="purpose",
                    new_value=PURPOSE_NEW,
                    reason=PURPOSE_REASON,
                ),
            ),
        ),
        expected_version=claimed.version,
        idempotency_key="f006-sec-idem-0002",
        context=_context(),
    )
    dumped = json.dumps(unit.outbox, default=str)
    lowered = dumped.lower()
    assert all(token.lower() not in lowered for token in _FORBIDDEN_OUTBOX)
    assert any(item.get("event_type") == "review.decided" for item in unit.outbox)
    decided = next(item for item in unit.outbox if item.get("event_type") == "review.decided")
    payload = decided.get("payload")
    assert isinstance(payload, dict)
    assert payload.get("action") == "APPROVE_WITH_EDITS"
    assert payload.get("publish_eligible") is True
