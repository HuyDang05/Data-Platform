"""Aggregate credential, tenant and read-only invariants for F001."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import psycopg
import pytest
from fastapi.testclient import TestClient
from scripts.dev import scan_secret_paths

from data_platform.foundation.api.app import create_app
from data_platform.layer1.api.router import mount_source_registry_routes
from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import SourceConfiguration, SslMode
from data_platform.layer1.infrastructure.postgres.connector import DirectPostgresqlConnector
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 14, 12, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CORRELATION_ID = UUID("33333333-3333-4333-8333-333333333333")


class _Secret:
    def get_secret_value(self) -> str:
        return "local-test-token"


class _Settings:
    environment_id = "f001-test"
    tenant_id = "synthetic-tenant"

    def development_token(self) -> _Secret:
        return _Secret()


def _configuration() -> SourceConfiguration:
    return SourceConfiguration.create(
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


def _scope() -> DiscoveryScope:
    return DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(
            ScopeRule(
                ScopeEffect.ALLOW,
                "public",
                "*",
                (ObjectType.TABLE, ObjectType.VIEW),
            ),
        ),
        created_by="local-developer",
        created_at=NOW,
    )


@pytest.mark.security
def test_all_cross_tenant_resource_surfaces_are_concealed_before_use_cases() -> None:
    surfaces = ("sources", "source", "run", "assets", "asset", "versions")
    use_cases = {name: MagicMock() for name in surfaces}
    app = create_app(settings=cast(Any, _Settings()), clock=FixedClock(NOW))
    mount_source_registry_routes(
        app,
        register_source=MagicMock(),
        list_sources=use_cases["sources"],
        get_source=use_cases["source"],
        get_operation_run=use_cases["run"],
        list_assets=use_cases["assets"],
        get_asset=use_cases["asset"],
        list_asset_versions=use_cases["versions"],
    )
    client = TestClient(app)
    headers = layer1_headers(tenant_id="alternate-tenant")
    responses = (
        client.get("/api/v1/sources", headers=headers),
        client.get(f"/api/v1/sources/{SOURCE_ID}", headers=headers),
        client.get(f"/api/v1/operation-runs/{RUN_ID}", headers=headers),
        client.get("/api/v1/assets", headers=headers),
        client.get(f"/api/v1/assets/{RUN_ID}", headers=headers),
        client.get(f"/api/v1/assets/{RUN_ID}/versions", headers=headers),
    )

    assert all(response.status_code == 404 for response in responses)
    assert all(response.json()["code"] == "NOT_FOUND" for response in responses)
    assert all(not use_case.execute.called for use_case in use_cases.values())


@pytest.mark.security
def test_operation_message_and_changed_f001_files_contain_no_resolved_credential() -> None:
    message = Layer1OperationTaskV1(
        schema_version="1.0",
        producer="data-platform-api",
        operation="discovery",
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        configuration_version=1,
        scope_version=1,
        environment_id="f001-test",
        tenant_id="synthetic-tenant",
        correlation_id=CORRELATION_ID,
        idempotency_key="f001-security",
        request_checksum="a" * 64,
        published_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
    ).model_dump(mode="json")
    serialized = json.dumps(message)
    production_files = tuple(Path("src/data_platform/layer1").rglob("*.py"))
    scan = scan_secret_paths(
        (
            *production_files,
            Path("infra/fixtures/crm/v1-schema.sql"),
            Path("infra/fixtures/crm/v2-add-loyalty-tier.sql"),
        )
    )

    assert _configuration().credential_ref not in serialized
    assert "postgresql://" not in serialized
    assert not ({"password", "dsn", "host", "credential_ref", "metadata"} & set(message))
    assert scan.finding_count == 0


@pytest.mark.security
def test_catalog_collection_starts_read_only_and_uses_only_selects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.side_effect = [
        MagicMock(),
        MagicMock(fetchall=MagicMock(return_value=[])),
        MagicMock(fetchall=MagicMock(return_value=[])),
        MagicMock(fetchall=MagicMock(return_value=[])),
    ]
    monkeypatch.setattr(psycopg, "connect", MagicMock(return_value=connection))

    DirectPostgresqlConnector(FixedClock(NOW)).collect_metadata(
        _configuration(),
        ResolvedPostgresqlCredential("crm-reader", "runtime-" + "value"),
        _scope(),
        deadline_at=NOW + timedelta(seconds=120),
    )

    statements = [str(call.args[0]).strip().upper() for call in connection.execute.call_args_list]
    assert "REPEATABLE READ, READ ONLY" in statements[0]
    assert all(statement.startswith(("SET TRANSACTION", "SELECT")) for statement in statements)
