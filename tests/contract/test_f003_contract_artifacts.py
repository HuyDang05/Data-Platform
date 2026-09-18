"""Reviewed F003 v3 contract and legacy compatibility evidence."""

from __future__ import annotations

import json

import pytest
import yaml

from scripts.verify_contracts import (
    F002_REVIEWED_QUEUE_SCHEMA,
    F003_REVIEWED_OPENAPI,
    F003_REVIEWED_QUEUE_SCHEMA,
    verify_reviewed_f003_contracts,
)


@pytest.mark.contract
def test_f003_openapi_and_task_v1_are_valid_and_version_isolated() -> None:
    report = verify_reviewed_f003_contracts()

    assert report.openapi_operations == 14
    assert report.openapi_schemas > 0
    assert report.local_references > 0
    assert report.queue_v1_compatible is True
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f003_contract_has_closed_capability_unions_and_no_execution_routes() -> None:
    document = yaml.safe_load(F003_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    paths = document["paths"]
    schemas = document["components"]["schemas"]

    assert paths and all(path.startswith("/api/v3/") for path in paths)
    forbidden = ("tools/call", "resources/read", "prompts/get", "business-operations")
    assert not any(any(token in path for token in forbidden) for path in paths)
    assert schemas["SourceType"]["enum"] == ["POSTGRESQL", "PDF_COLLECTION", "REST_API", "MCP"]
    assert schemas["AssetType"]["enum"][-3:] == [
        "API_OPERATION",
        "MCP_RESOURCE",
        "MCP_TOOL",
    ]
    assert schemas["SourceCreate"]["discriminator"]["propertyName"] == "source_type"
    assert schemas["CanonicalMetadata"]["discriminator"]["propertyName"] == "metadata_kind"


@pytest.mark.contract
def test_f003_task_contract_is_exact_f002_semantic_copy() -> None:
    f002 = json.loads(F002_REVIEWED_QUEUE_SCHEMA.read_text(encoding="utf-8"))
    f003 = json.loads(F003_REVIEWED_QUEUE_SCHEMA.read_text(encoding="utf-8"))

    assert f003 == f002
