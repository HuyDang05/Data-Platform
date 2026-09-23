"""GET ProcessingPlan and layer1.asset.published envelope contract."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from scripts.verify_contracts import F007_EVENTS_SCHEMA, F007_PLAN_SCHEMA

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v7.router import mount_layer1_v7_routes
from data_platform.layer1.contracts.v7.processing_plan import ProcessingPlanView
from data_platform.layer1.domain.processing_plan import ProcessingPlan, create_processing_plan
from data_platform.layer1.domain.publication_events import asset_published_event
from data_platform.layer1.domain.publication_states import CatalogTrustState
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 23, 8, 0, tzinfo=UTC)
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PLAN_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
CORRELATION = UUID("33333333-3333-4333-8333-333333333333")


def _scratch() -> Path:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "f007-handoff-contract"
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
            "compose_project": "data-platform-f007-handoff-contract",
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


def _ready_plan() -> ProcessingPlan:
    draft = create_processing_plan(
        tenant_id="synthetic-tenant",
        asset_id=ASSET_ID,
        asset_version=1,
        asset_type="TABLE",
        trust_state=CatalogTrustState.VERIFIED,
        source_id=SOURCE_ID,
        source_type="POSTGRESQL",
        raw_reference="ERP_DB.public.tbl_24",
        recommended_processors=("STRUCTURED_EXTRACTION",),
        correlation_id=CORRELATION,
        created_at=NOW,
        plan_id=PLAN_ID,
        pii_summary=("EMAIL",),
        quality_gates=({"gate": "completeness", "expectation": "required"},),
    )
    return draft.mark_ready(
        {
            "external_id": "om-tbl-24",
            "catalog_fqn": f"synthetic-tenant.{SOURCE_ID}.public.tbl_24",
            "catalog_kind": "TABLE",
            "external_version": "1",
            "etag": "etag-1",
        }
    )


def _client(getter: MagicMock) -> TestClient:
    app = create_app(settings=_settings(), clock=FixedClock(NOW))
    mount_layer1_v7_routes(app, get_processing_plan=getter)
    return TestClient(app)


def _headers() -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key="f007-handoff-0001"),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": "steward-hr",
    }


@pytest.mark.contract
def test_get_processing_plan_returns_ready_schema_1_0() -> None:
    getter = MagicMock()
    getter.execute.return_value = _ready_plan()
    client = _client(getter)
    response = client.get(f"/api/v7/processing-plans/{PLAN_ID}", headers=_headers())
    assert response.status_code == 200
    body = response.json()
    view = ProcessingPlanView.model_validate(body)
    assert view.schema_version == "1.0"
    assert view.status.value == "READY"
    assert "STRUCTURED_EXTRACTION" in view.recommended_processors
    schema = json.loads(F007_PLAN_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(body)


@pytest.mark.contract
def test_asset_published_envelope_matches_schema() -> None:
    payload = asset_published_event(
        tenant_id="synthetic-tenant",
        asset_id=ASSET_ID,
        asset_version=1,
        trust_state="VERIFIED",
        catalog_ref=f"synthetic-tenant.{SOURCE_ID}.public.tbl_24",
        processing_plan_id=PLAN_ID,
        processing_plan_version=1,
        correlation_id=CORRELATION,
        occurred_at=NOW,
    )
    schema = json.loads(F007_EVENTS_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(payload)
    assert payload["event_type"] == "layer1.asset.published"
    assert payload["processing_plan_id"] == str(PLAN_ID)
