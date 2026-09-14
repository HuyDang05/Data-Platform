"""US1 public source registry HTTP contract tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.router import mount_source_registry_routes
from data_platform.layer1.application.use_cases.register_source import SourceRegistration
from data_platform.layer1.application.use_cases.start_operation import StartOperationResult
from data_platform.layer1.application.use_cases.update_source import (
    SourceConfigurationUpdate,
    SourceScopeUpdate,
)
from data_platform.layer1.contracts.sources import (
    DiscoveryScopeView,
    ScopeRuleContract,
    SourceConfigurationView,
    SourceDetail,
    SourceSummary,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration, SslMode
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers, source_registration

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _reviewed() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        yaml.safe_load(
            Path("specs/002-register-postgresql-source/contracts/openapi.yaml").read_text(
                encoding="utf-8"
            )
        ),
    )


def _settings(tmp_path: Path) -> EnvironmentConfiguration:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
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
            "compose_project": "data-platform-f001-contract",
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


def _domain_registration() -> SourceRegistration:
    configuration = SourceConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        host="crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.DISABLE,
        created_by="local-developer",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="crm-demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        description="Synthetic CRM source",
        source_id=SOURCE_ID,
    )
    scope = DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,)),),
        created_by="local-developer",
        created_at=NOW,
    )
    return SourceRegistration(source, configuration, scope)


def _detail() -> SourceDetail:
    return SourceDetail(
        source=SourceSummary(
            source_id=SOURCE_ID,
            name="crm-demo",
            source_type="POSTGRESQL",
            lifecycle="DRAFT",
            health="UNKNOWN",
            configuration_version=1,
            scope_version=1,
            created_at=NOW,
            updated_at=NOW,
        ),
        description="Synthetic CRM source",
        configuration=SourceConfigurationView(
            version=1,
            host="crm-db",
            port=5432,
            database_name="crm_dev",
            credential_ref="local://crm-demo",
            ssl_mode="disable",
        ),
        scope=DiscoveryScopeView(
            version=1,
            fingerprint="a" * 64,
            rules=(
                ScopeRuleContract(
                    effect="ALLOW",
                    schema_pattern="public",
                    object_pattern="*",
                    object_types=("TABLE",),
                ),
            ),
        ),
    )


def _client(tmp_path: Path) -> tuple[TestClient, MagicMock, MagicMock, MagicMock]:
    register = MagicMock()
    register.execute.return_value = _domain_registration()
    list_sources = MagicMock()
    list_sources.execute.return_value = (_detail().source,)
    get_source = MagicMock()
    get_source.execute.return_value = _detail()
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_source_registry_routes(
        app,
        register_source=register,
        list_sources=list_sources,
        get_source=get_source,
    )
    return TestClient(app), register, list_sources, get_source


def _headers() -> dict[str, str]:
    headers = layer1_headers()
    headers["Authorization"] = "Bearer token-test-value"
    return headers


@pytest.mark.contract
def test_runtime_phase3_paths_operations_and_statuses_match_reviewed_contract(
    tmp_path: Path,
) -> None:
    client, _, _, _ = _client(tmp_path)
    actual = cast(FastAPI, client.app).openapi()
    reviewed_paths = _reviewed()["paths"]

    for path, method in (
        ("/api/v1/sources", "post"),
        ("/api/v1/sources", "get"),
        ("/api/v1/sources/{source_id}", "get"),
    ):
        expected = reviewed_paths[path][method]
        observed = actual["paths"][path][method]
        assert observed["operationId"] == expected["operationId"]
        assert set(observed["responses"]) == set(expected["responses"])
        assert {parameter["name"] for parameter in observed["parameters"]} == {
            "X-Environment-ID",
            "X-Tenant-ID",
            "X-Correlation-ID",
        } | ({"source_id"} if "{source_id}" in path else set())


@pytest.mark.contract
def test_post_list_and_detail_return_closed_versioned_source_contracts(tmp_path: Path) -> None:
    client, register, list_sources, get_source = _client(tmp_path)

    created = client.post("/api/v1/sources", headers=_headers(), json=source_registration())
    listed = client.get("/api/v1/sources", headers=_headers())
    detail = client.get(f"/api/v1/sources/{SOURCE_ID}", headers=_headers())

    assert created.status_code == 201
    assert created.json()["source"]["lifecycle"] == "DRAFT"
    assert created.json()["source"]["health"] == "UNKNOWN"
    assert listed.status_code == 200 and len(listed.json()) == 1
    assert detail.status_code == 200 and detail.json()["source"]["source_id"] == str(SOURCE_ID)
    assert "password" not in created.text.lower()
    register.execute.assert_called_once()
    list_sources.execute.assert_called_once()
    get_source.execute.assert_called_once()


@pytest.mark.contract
def test_nested_plaintext_secret_and_unknown_fields_are_rejected_before_use_case(
    tmp_path: Path,
) -> None:
    client, register, _, _ = _client(tmp_path)
    document = source_registration()
    configuration = cast(dict[str, object], document["configuration"])
    configuration["options"] = {"password": "plaintext-canary"}

    response = client.post("/api/v1/sources", headers=_headers(), json=document)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "plaintext-canary" not in response.text
    register.execute.assert_not_called()


@pytest.mark.contract
def test_phase4_configuration_and_connection_routes_match_reviewed_contract(
    tmp_path: Path,
) -> None:
    client, _, _, _ = _client(tmp_path)
    app = cast(FastAPI, client.app)
    registration = _domain_registration()
    next_configuration = SourceConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=2,
        host="new-crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.REQUIRE,
        created_by="local-developer",
        created_at=NOW,
    )
    updated_source = registration.source.with_configuration(next_configuration, now=NOW)
    update = MagicMock()
    update.execute.return_value = SourceConfigurationUpdate(
        updated_source, next_configuration, registration.scope
    )
    run = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=2,
        scope_version=None,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW.replace(second=30),
    )
    start = MagicMock()
    start.execute.return_value = StartOperationResult(run, True)
    app.state.update_source_configuration = update
    app.state.start_connection_test = start

    actual = app.openapi()
    reviewed = _reviewed()["paths"]
    for path, method in (
        ("/api/v1/sources/{source_id}/configuration", "put"),
        ("/api/v1/sources/{source_id}/connection-tests", "post"),
    ):
        assert actual["paths"][path][method]["operationId"] == reviewed[path][method]["operationId"]
        assert set(actual["paths"][path][method]["responses"]) == set(
            reviewed[path][method]["responses"]
        )

    configuration_document = cast(dict[str, object], source_registration()["configuration"])
    changed = client.put(
        f"/api/v1/sources/{SOURCE_ID}/configuration",
        headers=_headers(),
        json=configuration_document,
    )
    accepted = client.post(
        f"/api/v1/sources/{SOURCE_ID}/connection-tests",
        headers={**_headers(), "Idempotency-Key": "connection:contract"},
    )
    start.execute.return_value = StartOperationResult(run, False)
    existing = client.post(
        f"/api/v1/sources/{SOURCE_ID}/connection-tests",
        headers={**_headers(), "Idempotency-Key": "connection:contract"},
    )

    assert changed.status_code == 201
    assert changed.json()["source"]["configuration_version"] == 2
    assert accepted.status_code == 202 and existing.status_code == 200
    assert accepted.json()["run_id"] == str(run.id)


@pytest.mark.contract
def test_scope_version_route_matches_contract_and_maps_empty_allow_to_config_error(
    tmp_path: Path,
) -> None:
    client, _, _, _ = _client(tmp_path)
    app = cast(FastAPI, client.app)
    registration = _domain_registration()
    next_scope = DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=2,
        rules=(
            ScopeRule(
                ScopeEffect.ALLOW,
                "public",
                "customer*",
                (ObjectType.TABLE, ObjectType.VIEW),
            ),
        ),
        created_by="local-developer",
        created_at=NOW,
    )
    updated_source = registration.source.with_scope(next_scope, now=NOW)
    update = MagicMock()
    update.execute.return_value = SourceScopeUpdate(
        updated_source, registration.configuration, next_scope
    )
    app.state.update_discovery_scope = update
    path = "/api/v1/sources/{source_id}/scope"

    actual = app.openapi()["paths"][path]["put"]
    reviewed = _reviewed()["paths"][path]["put"]
    assert actual["operationId"] == reviewed["operationId"]
    assert set(actual["responses"]) == set(reviewed["responses"])

    valid_scope = cast(dict[str, object], source_registration()["scope"])
    changed = client.put(
        f"/api/v1/sources/{SOURCE_ID}/scope",
        headers=_headers(),
        json=valid_scope,
    )
    invalid_scope = {"schema_version": "1.0", "producer": "contract-test", "rules": []}
    rejected = client.put(
        f"/api/v1/sources/{SOURCE_ID}/scope",
        headers=_headers(),
        json=invalid_scope,
    )

    assert changed.status_code == 201
    assert changed.json()["source"]["scope_version"] == 2
    assert rejected.status_code == 422
    assert rejected.json()["code"] == "CONFIG_ERROR"
    update.execute.assert_called_once()
