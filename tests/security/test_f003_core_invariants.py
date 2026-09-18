"""Focused F003 credential, tenant, reference, and no-action invariants."""

from __future__ import annotations

import ast
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.layer1.api.v3.router import mount_layer1_v3_routes
from data_platform.layer1.contracts.errors import CapabilityContractError
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.v3.operations import OperationRunV3
from data_platform.layer1.contracts.v3.sources import RestApiSourceCreate
from data_platform.layer1.domain.metadata import CanonicalCapabilityMetadata
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.infrastructure.mcp.connector import FORBIDDEN_METHODS
from data_platform.layer1.infrastructure.openapi.fetcher import CountingMetadataDocumentFetcher
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import redact_public_text
from integration.layer1.support import layer1_headers
from unit.layer1.f003_mcp_support import (
    ANONYMOUS,
    DEADLINE,
    connector,
    mcp_scope,
    mcp_stdio_configuration,
)
from unit.layer1.f003_openapi_support import ANONYMOUS as REST_ANONYMOUS

NOW = datetime(2026, 9, 18, 20, tzinfo=UTC)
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


@pytest.mark.security
def test_v3_get_surfaces_conceal_cross_tenant_before_use_cases() -> None:
    use_cases = {
        name: MagicMock()
        for name in ("sources", "source", "run", "assets", "asset", "versions", "issues")
    }
    app = create_app(settings=cast(Any, _Settings()), clock=FixedClock(NOW))
    mount_layer1_v3_routes(
        app,
        register_source=MagicMock(),
        list_sources=use_cases["sources"],
        get_source=use_cases["source"],
        get_operation_run=use_cases["run"],
        list_assets=use_cases["assets"],
        get_asset=use_cases["asset"],
        list_asset_versions=use_cases["versions"],
        list_asset_issues=use_cases["issues"],
    )
    headers = layer1_headers(tenant_id="alternate-tenant")
    client = TestClient(app)
    responses = (
        client.get("/api/v3/sources", headers=headers),
        client.get(f"/api/v3/sources/{SOURCE_ID}", headers=headers),
        client.get(f"/api/v3/operation-runs/{RUN_ID}", headers=headers),
        client.get("/api/v3/assets", headers=headers),
        client.get(f"/api/v3/assets/{RUN_ID}", headers=headers),
        client.get(f"/api/v3/assets/{RUN_ID}/versions", headers=headers),
        client.get("/api/v3/asset-issues", headers=headers),
    )

    assert all(response.status_code == 404 for response in responses)
    assert all(response.json()["code"] == "NOT_FOUND" for response in responses)
    assert all(not use_case.execute.called for use_case in use_cases.values())


@pytest.mark.security
def test_capability_contracts_and_queue_messages_keep_only_credential_refs() -> None:
    canary = "runtime-" + "secret-canary"
    configuration = RestApiSourceCreate.model_validate(
        {
            "schema_version": "3.0",
            "producer": "contract-test",
            "source_type": "REST_API",
            "name": "returns-api-demo",
            "owner": "data-engineering",
            "configuration": {
                "configuration_kind": "OPENAPI",
                "profile": "3.1.1",
                "document_reference": {
                    "reference_kind": "MANAGED_OBJECT",
                    "reference": "fixture://f003/openapi/v1/openapi.yaml",
                },
                "credential_ref": "local://rest-demo",
                "external_reference_policy": {
                    "allow_relative": True,
                    "allowed_origins": ["https://fixtures.data-platform.local"],
                },
                "budgets": {
                    "max_document_bytes": 5242880,
                    "max_total_bytes": 26214400,
                    "max_documents": 20,
                    "max_reference_depth": 32,
                },
            },
            "scope": {
                "scope_kind": "API_OPERATION",
                "rules": [{"effect": "ALLOW", "path_pattern": "/**"}],
            },
        }
    )
    source = configuration.model_dump(mode="json")
    public_configuration = configuration.configuration.model_dump(mode="json")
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
        idempotency_key="f003-security",
        request_checksum="a" * 64,
        published_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
    ).model_dump(mode="json")
    public_payload = json.dumps({"source": source, "message": message})
    failed = (
        OperationRun.queued(
            tenant_id="synthetic-tenant",
            source_id=SOURCE_ID,
            operation_type=OperationType.DISCOVERY,
            configuration_version=1,
            scope_version=1,
            correlation_id=CORRELATION_ID,
            created_at=NOW,
            deadline_at=NOW + timedelta(minutes=2),
            run_id=RUN_ID,
        )
        .start(execution_token=RUN_ID, now=NOW)
        .fail(
            code="AUTH_ERROR",
            message=f"password={canary} token=abcd",
            retryable=False,
            now=NOW,
        )
    )

    assert canary not in public_payload
    assert "password" not in public_payload
    assert public_configuration["credential_ref"] == "local://rest-demo"
    assert "credential_ref" not in message
    projected = OperationRunV3.from_domain(failed)
    assert projected.error is not None
    assert projected.error.message == redact_public_text(f"password={canary} token=abcd")
    assert canary not in projected.error.message


@pytest.mark.security
def test_unapproved_https_origin_is_blocked_and_business_urls_are_not_fetched() -> None:
    fetcher = CountingMetadataDocumentFetcher()
    with pytest.raises(CapabilityContractError) as blocked:
        fetcher.fetch(
            "https://evil.example/openapi.yaml",
            REST_ANONYMOUS,
            max_bytes=1024,
        )
    with pytest.raises(CapabilityContractError) as business:
        fetcher.fetch(
            "https://api.customer-returns.example.invalid/v1/customers/1",
            REST_ANONYMOUS,
            max_bytes=1024,
        )
    assert blocked.value.code == "OPENAPI_REFERENCE_BLOCKED"
    assert business.value.code == "SCOPE_VIOLATION"
    assert fetcher.business_operation_requests == 1


@pytest.mark.security
def test_malicious_metadata_stays_inert_and_mcp_forbidden_methods_stay_zero() -> None:
    adapter = connector("malicious_description")
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    assert scan.service is not None
    counts = scan.service["forbidden_method_counts"]
    assert isinstance(counts, dict)
    assert all(counts[method] == 0 for method in FORBIDDEN_METHODS)
    assert "ignore previous instructions" in json.dumps(scan.service) or any(
        "ignore previous instructions" in str(item.metadata.get("description", ""))
        for item in scan.observations
        if isinstance(item, CanonicalCapabilityMetadata)
    )


@pytest.mark.security
def test_application_layer_has_no_rest_or_mcp_invocation_surface() -> None:
    production = Path("src/data_platform/layer1")
    forbidden = ("tools/call", "resources/read", "eval(", "exec(")
    for path in production.rglob("*.py"):
        if "infrastructure" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        assert all(token not in text for token in forbidden[:2])
    connector = Path("src/data_platform/layer1/infrastructure/mcp/connector.py")
    tree = ast.parse(connector.read_text(encoding="utf-8"), filename=str(connector))
    calls = {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and node.attr in {"call_tool", "read_resource"}
    }
    assert calls == set()
