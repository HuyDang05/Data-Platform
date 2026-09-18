"""Aggregate tenant, credential, read-only, and no-content invariants for F002."""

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
from data_platform.layer1.api.v2.router import mount_layer1_v2_routes
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.v2.assets import MetadataVersionV2, PdfMetadataV2
from data_platform.layer1.contracts.v2.sources import PdfCollectionConfiguration
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 17, 12, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CORRELATION_ID = UUID("33333333-3333-4333-8333-333333333333")


class _Secret:
    def get_secret_value(self) -> str:
        return "local-test-token"


class _Settings:
    environment_id = "f002-test"
    tenant_id = "synthetic-tenant"

    def development_token(self) -> _Secret:
        return _Secret()


@pytest.mark.security
def test_all_v2_resource_surfaces_conceal_cross_tenant_requests_before_use_cases() -> None:
    use_cases = {
        name: MagicMock()
        for name in ("sources", "source", "run", "assets", "asset", "versions", "issues")
    }
    app = create_app(settings=cast(Any, _Settings()), clock=FixedClock(NOW))
    mount_layer1_v2_routes(
        app,
        register_source=MagicMock(),
        list_sources=use_cases["sources"],
        get_source=use_cases["source"],
        update_source_configuration=MagicMock(),
        update_discovery_scope=MagicMock(),
        get_operation_run=use_cases["run"],
        list_assets=use_cases["assets"],
        get_asset=use_cases["asset"],
        list_asset_versions=use_cases["versions"],
        list_asset_issues=use_cases["issues"],
    )
    headers = layer1_headers(tenant_id="alternate-tenant")
    client = TestClient(app)
    responses = (
        client.get("/api/v2/sources", headers=headers),
        client.get(f"/api/v2/sources/{SOURCE_ID}", headers=headers),
        client.get(f"/api/v2/operation-runs/{RUN_ID}", headers=headers),
        client.get("/api/v2/assets", headers=headers),
        client.get(f"/api/v2/assets/{RUN_ID}", headers=headers),
        client.get(f"/api/v2/assets/{RUN_ID}/versions", headers=headers),
        client.get("/api/v2/asset-issues", headers=headers),
    )

    assert all(response.status_code == 404 for response in responses)
    assert all(response.json()["code"] == "NOT_FOUND" for response in responses)
    assert all(not use_case.execute.called for use_case in use_cases.values())


@pytest.mark.security
def test_pdf_configuration_and_queue_message_never_publish_resolved_credentials() -> None:
    canary = "runtime-" + "secret-canary"
    configuration = PdfCollectionConfiguration(
        configuration_kind="S3_COMPATIBLE_PDF",
        endpoint_origin="http://minio:9000",
        bucket="f002-documents",
        root_prefix="documents/",
        region="us-east-1",
        addressing_style="path",
        credential_ref="local://pdf-demo-readonly",
    ).model_dump(mode="json")
    message = Layer1OperationTaskV1(
        schema_version="1.0",
        producer="data-platform-api",
        operation="discovery",
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        configuration_version=1,
        scope_version=1,
        environment_id="f002-test",
        tenant_id="synthetic-tenant",
        correlation_id=CORRELATION_ID,
        idempotency_key="f002-security",
        request_checksum="a" * 64,
        published_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
    ).model_dump(mode="json")
    public_payload = json.dumps({"configuration": configuration, "message": message})

    assert canary not in public_payload
    assert "secret_access_key" not in public_payload
    assert "session_token" not in public_payload
    assert configuration["credential_ref"] == "local://pdf-demo-readonly"
    assert "credential_ref" not in message


@pytest.mark.security
def test_object_store_connector_invokes_only_read_operations_on_s3_client() -> None:
    path = Path("src/data_platform/layer1/infrastructure/object_store/connector.py")
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    client_methods = {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "client"
    }

    assert client_methods == {"get_object", "head_bucket", "head_object", "list_objects_v2"}


def _field_names(schema: object) -> set[str]:
    names: set[str] = set()
    if isinstance(schema, dict):
        properties = schema.get("properties")
        if isinstance(properties, dict):
            names.update(str(name) for name in properties)
        for value in schema.values():
            names.update(_field_names(value))
    elif isinstance(schema, list):
        for value in schema:
            names.update(_field_names(value))
    return names


@pytest.mark.security
def test_public_pdf_contract_and_inspector_have_no_content_extraction_surface() -> None:
    fields = _field_names(PdfMetadataV2.model_json_schema()) | _field_names(
        MetadataVersionV2.model_json_schema()
    )
    inspector = Path("src/data_platform/layer1/infrastructure/object_store/pdf.py").read_text(
        encoding="utf-8"
    )

    assert {"content", "text", "chunks", "embeddings", "prompt", "llm"}.isdisjoint(fields)
    assert "extract_text" not in inspector
    assert "reader.pages" in inspector
