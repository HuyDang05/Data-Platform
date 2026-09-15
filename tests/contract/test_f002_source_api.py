"""F002/US1 public v2 source API contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v2.router import mount_layer1_v2_routes
from data_platform.layer1.application.use_cases.register_source import SourceRegistrationV2
from data_platform.layer1.application.use_cases.update_source import (
    SourceConfigurationUpdateV2Result,
    SourceScopeUpdateV2Result,
)
from data_platform.layer1.contracts.v2.sources import (
    SourceCreate,
    SourceDetailV2,
    SourceSummaryV2,
)
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import (
    AddressingStyle,
    FileCollectionConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers, pdf_source_registration

NOW = datetime(2026, 9, 15, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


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
            "compose_project": "data-platform-f002-contract",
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


def _registration(version: int = 1) -> SourceRegistrationV2:
    configuration = FileCollectionConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=version,
        endpoint_origin="http://minio:9000",
        bucket="f002-documents",
        root_prefix="documents/",
        region="us-east-1",
        addressing_style=AddressingStyle.PATH,
        credential_ref="local://pdf-demo-readonly",
        created_by="tester",
        created_at=NOW,
    )
    scope = FileDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(FileScopeRule(ScopeEffect.ALLOW, "**/*.pdf"),),
        created_by="tester",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="pdf-demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.PDF_COLLECTION,
    )
    if version > 1:
        source = source.with_configuration(configuration, now=NOW)
    return SourceRegistrationV2(source, configuration, scope)


def _client(tmp_path: Path) -> tuple[TestClient, MagicMock, MagicMock, MagicMock]:
    registration = _registration()
    register = MagicMock()
    register.execute.return_value = registration
    list_sources = MagicMock()
    list_sources.execute.return_value = (SourceSummaryV2.from_domain(registration.source),)
    get_source = MagicMock()
    get_source.execute.return_value = SourceDetailV2.from_domain(
        registration.source, registration.configuration, registration.scope
    )
    update_configuration = MagicMock()
    update_configuration.execute.return_value = SourceConfigurationUpdateV2Result(
        registration.source, registration.configuration, registration.scope
    )
    update_scope = MagicMock()
    update_scope.execute.return_value = SourceScopeUpdateV2Result(
        registration.source, registration.configuration, registration.scope
    )
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v2_routes(
        app,
        register_source=register,
        list_sources=list_sources,
        get_source=get_source,
        update_source_configuration=update_configuration,
        update_discovery_scope=update_scope,
    )
    return TestClient(app), register, update_configuration, update_scope


def _headers() -> dict[str, str]:
    return {**layer1_headers(), "Authorization": "Bearer token-test-value"}


@pytest.mark.contract
def test_v2_source_paths_and_discriminators_match_reviewed_contract(tmp_path: Path) -> None:
    client, _, _, _ = _client(tmp_path)
    actual = cast(FastAPI, client.app).openapi()
    reviewed = yaml.safe_load(
        Path("specs/003-discover-pdf-collection/contracts/openapi.yaml").read_text(encoding="utf-8")
    )

    for path, method in (
        ("/api/v2/sources", "post"),
        ("/api/v2/sources", "get"),
        ("/api/v2/sources/{source_id}", "get"),
        ("/api/v2/sources/{source_id}/configuration", "put"),
        ("/api/v2/sources/{source_id}/scope", "put"),
    ):
        assert (
            actual["paths"][path][method]["operationId"]
            == reviewed["paths"][path][method]["operationId"]
        )
    source_schema = SourceCreate.model_json_schema()
    assert source_schema["discriminator"]["propertyName"] == "source_type"


@pytest.mark.contract
def test_register_list_detail_and_version_routes_return_v2_discriminated_shapes(
    tmp_path: Path,
) -> None:
    client, _, _, _ = _client(tmp_path)
    document = pdf_source_registration()

    created = client.post("/api/v2/sources", headers=_headers(), json=document)
    listed = client.get("/api/v2/sources?source_type=PDF_COLLECTION", headers=_headers())
    detail = client.get(f"/api/v2/sources/{SOURCE_ID}", headers=_headers())
    changed = client.put(
        f"/api/v2/sources/{SOURCE_ID}/configuration",
        headers=_headers(),
        json={
            "schema_version": "2.0",
            "producer": "contract-test",
            "configuration": document["configuration"],
        },
    )
    scoped = client.put(
        f"/api/v2/sources/{SOURCE_ID}/scope",
        headers=_headers(),
        json={
            "schema_version": "2.0",
            "producer": "contract-test",
            "scope": document["scope"],
        },
    )

    assert {created.status_code, changed.status_code, scoped.status_code} == {201}
    assert listed.status_code == detail.status_code == 200
    assert created.json()["source"]["source_type"] == "PDF_COLLECTION"
    assert detail.json()["configuration"]["configuration_kind"] == "S3_COMPATIBLE_PDF"
    assert detail.json()["scope"]["scope_kind"] == "FILE_PATH"
    assert "plaintext" not in created.text.lower()


@pytest.mark.contract
def test_secret_bearing_or_mismatched_union_request_returns_safe_v2_error(tmp_path: Path) -> None:
    client, register, _, _ = _client(tmp_path)
    document = pdf_source_registration()
    configuration = dict(cast(dict[str, object], document["configuration"]))
    canary = "plaintext" + "-canary"
    configuration["password"] = canary
    document["configuration"] = configuration

    response = client.post("/api/v2/sources", headers=_headers(), json=document)

    assert response.status_code == 422
    assert response.json()["schema_version"] == "2.0"
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "plaintext-canary" not in response.text
    register.execute.assert_not_called()
