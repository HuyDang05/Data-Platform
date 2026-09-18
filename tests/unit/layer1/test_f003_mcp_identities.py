"""F003/US2 MCP identity, provenance and untrusted description rules."""

from __future__ import annotations

import pytest
from tests.unit.layer1.f003_mcp_support import (
    ANONYMOUS,
    DEADLINE,
    SOURCE_ID,
    connector,
    mcp_scope,
    mcp_stdio_configuration,
)

from data_platform.layer1.domain.metadata import (
    McpResourceIdentity,
    McpResourceKind,
    McpToolIdentity,
    canonicalize_capability_metadata,
    stable_asset_id,
)


@pytest.mark.unit
def test_resource_template_and_tool_identities_are_stable() -> None:
    adapter = connector()
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    for item in scan.observations:
        candidate = canonicalize_capability_metadata("synthetic-tenant", SOURCE_ID, item)
        assert candidate.asset_id == stable_asset_id("synthetic-tenant", SOURCE_ID, item.identity)
        assert candidate.metadata.provenance["profile"] == "2025-11-25"
    assert any(
        isinstance(item.identity, McpResourceIdentity)
        and item.identity.resource_kind is McpResourceKind.TEMPLATE
        for item in scan.observations
    )
    assert any(isinstance(item.identity, McpToolIdentity) for item in scan.observations)


@pytest.mark.unit
def test_duplicate_capability_does_not_overwrite_first_observation() -> None:
    adapter = connector("duplicate")
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    names = [
        item.metadata.get("title")
        for item in scan.observations
        if isinstance(item.identity, McpToolIdentity)
        and item.identity.canonical_name == "search_customer"
    ]
    assert names == ["Search customer"]
