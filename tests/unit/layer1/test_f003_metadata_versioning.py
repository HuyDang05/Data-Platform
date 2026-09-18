"""F003/US4 semantic fingerprints and structured REST/MCP diffs."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetType,
    CanonicalCapabilityMetadata,
    ChangeType,
    McpResourceIdentity,
    McpResourceKind,
    McpToolIdentity,
    canonicalize_capability_metadata,
    diff_canonical_capability_metadata,
)

SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _operation(**overrides: object) -> CanonicalCapabilityMetadata:
    payload = {
        "parameters": [
            {"name": "include", "in": "query", "required": False, "schema_type": "string"}
        ],
        "request_bodies": [],
        "responses": [
            {
                "status": "200",
                "description": "ok",
                "content_types": ["application/json"],
                "schema": {"type": "object"},
            }
        ],
        "security_requirements": [{"DemoApiKey": []}],
        "deprecated": False,
        "specification": {"profile": "3.1.1", "document_checksum": "a" * 64},
        "cursor": "page-1",
    }
    payload.update(overrides)
    return CanonicalCapabilityMetadata(
        asset_type=AssetType.API_OPERATION,
        identity=ApiOperationIdentity("GET", "/customers/{id}"),
        display_name="GET /customers/{id}",
        metadata=payload,
        provenance={"raw_snapshot_ref": "run-1", "observed_at": "ignored"},
    )


def _tool(
    *,
    annotations: dict[str, object] | None = None,
    schema: dict[str, object] | None = None,
) -> CanonicalCapabilityMetadata:
    return CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_TOOL,
        identity=McpToolIdentity("search_customer"),
        display_name="Search customer",
        metadata={
            "annotations": annotations or {"readOnlyHint": True},
            "input_schema": schema or {"type": "object"},
            "ordinal": 3,
        },
        provenance={"policy_version": "f003-demo-v1"},
    )


@pytest.mark.unit
def test_f003_fingerprint_excludes_volatile_fields_and_uses_jcs() -> None:
    first = canonicalize_capability_metadata("tenant-a", SOURCE_ID, _operation())
    second = canonicalize_capability_metadata(
        "tenant-a",
        SOURCE_ID,
        _operation(
            cursor="page-9", specification={"profile": "3.1.1", "document_checksum": "b" * 64}
        ),
    )
    assert first.fingerprint == second.fingerprint
    assert first.fingerprint_algorithm == "sha256-jcs-f003-v1"
    assert first.asset_id == second.asset_id


@pytest.mark.unit
def test_rest_schema_and_security_changes_are_classified() -> None:
    before = canonicalize_capability_metadata("tenant-a", SOURCE_ID, _operation()).metadata
    after = canonicalize_capability_metadata(
        "tenant-a",
        SOURCE_ID,
        _operation(
            parameters=[
                {"name": "include", "in": "query", "required": False, "schema_type": "integer"}
            ],
            security_requirements=[{"DemoOAuth": ["returns:read"]}],
        ),
    ).metadata
    changes = diff_canonical_capability_metadata(before, after)
    by_type = {item.change_type: item for item in changes}
    assert ChangeType.SCHEMA_CHANGED in by_type
    assert by_type[ChangeType.SCHEMA_CHANGED].subject == "parameter:include/schema"
    assert ChangeType.SECURITY_CHANGED in by_type
    assert by_type[ChangeType.SECURITY_CHANGED].subject == "security_requirements"


@pytest.mark.unit
def test_mcp_schema_and_policy_changes_are_classified() -> None:
    before = canonicalize_capability_metadata("tenant-a", SOURCE_ID, _tool()).metadata
    schema_after = canonicalize_capability_metadata(
        "tenant-a",
        SOURCE_ID,
        _tool(schema={"type": "object", "properties": {"limit": {"type": "integer"}}}),
    ).metadata
    policy_after = canonicalize_capability_metadata(
        "tenant-a",
        SOURCE_ID,
        _tool(annotations={"destructiveHint": True}),
    ).metadata
    schema_changes = diff_canonical_capability_metadata(before, schema_after)
    policy_changes = diff_canonical_capability_metadata(before, policy_after)
    assert [item.change_type for item in schema_changes] == [ChangeType.SCHEMA_CHANGED]
    assert schema_changes[0].subject == "tool.input_schema"
    assert ChangeType.POLICY_CHANGED in {item.change_type for item in policy_changes}
    assert any(item.subject == "tool.execution_policy" for item in policy_changes)


@pytest.mark.unit
def test_resource_mime_type_is_metadata_change_and_identity_mismatch_is_rejected() -> None:
    before = CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_RESOURCE,
        identity=McpResourceIdentity(McpResourceKind.RESOURCE, "docs://returns-policy"),
        display_name="Returns policy",
        metadata={"mime_type": "text/markdown"},
        provenance={},
    )
    after = replace(before, metadata={"mime_type": "text/plain"})
    changes = diff_canonical_capability_metadata(before, after)
    assert changes[0].change_type is ChangeType.METADATA_CHANGED
    assert changes[0].subject == "resource.mime_type"
    other = CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_TOOL,
        identity=McpToolIdentity("search_customer"),
        display_name="Search customer",
        metadata={},
        provenance={},
    )
    with pytest.raises(ValueError):
        diff_canonical_capability_metadata(before, other)
