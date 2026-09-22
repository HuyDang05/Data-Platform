"""GET decision package ETag and tenant concealment."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v6.router import mount_layer1_v6_routes
from data_platform.layer1.application.use_cases.get_decision_package import GetDecisionPackage
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v6.review import DecisionPackageView
from data_platform.layer1.domain.decision_package import PackageAsset, assemble_decision_package
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.layer1.infrastructure.review.file_directory import FileReviewerDirectory
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers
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
            "compose_project": "data-platform-f006-package-contract",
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


def _build_task(*, tenant: str = TENANT, domain: str = "HR") -> ReviewTask:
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
        known_domain=domain,
    )
    return build_review_task(
        policy=policy,
        plan=plan,
        tenant_id=tenant,
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f006-pkg-int-0001",
        created_at=NOW,
        task_id=TASK_ID,
    )


def _headers(actor: str = "steward-hr") -> dict[str, str]:
    return {
        **layer1_headers(),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": actor,
    }


@pytest.mark.integration
def test_get_package_sets_etag_header() -> None:
    task = _build_task()
    package = assemble_decision_package(
        task,
        asset=PackageAsset(
            asset_id=task.asset_id,
            asset_version=1,
            display_name="tbl_24",
            native_name="tbl_24",
            asset_type="TABLE",
            schema_fingerprint="c" * 64,
        ),
        claims=(),
        evidence_links=(),
        context_payload=None,
        conflicts=(),
        safety=None,
        existing_verified=(),
        principal_id="steward-hr",
    )
    getter = MagicMock()
    getter.execute.return_value = package
    app = create_app(settings=_settings(), clock=FixedClock(NOW))
    mount_layer1_v6_routes(app, get_decision_package=getter)
    response = TestClient(app).get(f"/api/v6/review-tasks/{TASK_ID}", headers=_headers())
    assert response.status_code == 200
    assert response.headers["etag"] == "1"
    DecisionPackageView.model_validate(response.json())
    getter.execute.assert_called_once()


@pytest.mark.integration
def test_other_tenant_package_is_not_found() -> None:
    asset_id = uuid4()
    unit = _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("email",))},
        _Source(SOURCE_ID),
    )
    task = _build_task()
    unit.insert_review_task(task)
    getter = GetDecisionPackage(_Repo(unit), FileReviewerDirectory())
    with pytest.raises(ResourceNotFoundError):
        getter.execute(
            task.id,
            context=AccessContext(
                environment_id="f001-test",
                tenant_id="alternate-tenant",
                actor_id="steward-hr",
                correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
            ),
        )
