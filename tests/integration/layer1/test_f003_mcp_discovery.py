"""F003/US2 MCP adapter discovery against gold and variant fixtures."""

from __future__ import annotations

import pytest
from tests.unit.layer1.f003_mcp_support import (
    ANONYMOUS,
    DEADLINE,
    GOLD_HTTP_ENDPOINT,
    connector,
    mcp_http_configuration,
    mcp_scope,
    mcp_stdio_configuration,
)

from data_platform.layer1.contracts.errors import CapabilityContractError, Layer1V3ErrorCode
from data_platform.layer1.domain.metadata import IssueCode, McpResourceIdentity, McpToolIdentity
from data_platform.layer1.infrastructure.mcp.connector import FORBIDDEN_METHODS


@pytest.mark.integration
def test_gold_stdio_and_http_discovery_zero_forbidden_methods() -> None:
    stdio = connector()
    http = connector(key=GOLD_HTTP_ENDPOINT)
    stdio_scan = stdio.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    http.test_connection(
        mcp_http_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    http_scan = http.collect_metadata(
        mcp_http_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    assert stdio_scan.included_count == 7
    assert http_scan.included_count == 7
    assert {type(item.identity) for item in stdio_scan.observations} >= {
        McpResourceIdentity,
        McpToolIdentity,
    }
    for scan in (stdio_scan, http_scan):
        counts = scan.service["forbidden_method_counts"] if scan.service else {}
        assert all(counts[method] == 0 for method in FORBIDDEN_METHODS)


@pytest.mark.integration
def test_unsupported_profile_is_protocol_error() -> None:
    adapter = connector("unsupported_profile")
    with pytest.raises(CapabilityContractError) as caught:
        adapter.collect_metadata(
            mcp_stdio_configuration(),
            ANONYMOUS,
            mcp_scope(),
            deadline_at=DEADLINE,
        )
    assert caught.value.code == Layer1V3ErrorCode.MCP_PROTOCOL_ERROR.value


@pytest.mark.integration
def test_malformed_capability_is_issued_and_complete() -> None:
    adapter = connector("malformed")
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    assert scan.is_complete
    assert any(issue.code is IssueCode.MCP_CAPABILITY_INVALID for issue in scan.issues)


@pytest.mark.integration
def test_duplicate_identity_is_quarantined() -> None:
    adapter = connector("duplicate")
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    uris = [
        item.identity.uri
        for item in scan.observations
        if isinstance(item.identity, McpResourceIdentity)
        and item.identity.uri == "crm://customers/{id}"
    ]
    tools = [
        item.identity.canonical_name
        for item in scan.observations
        if (
            isinstance(item.identity, McpToolIdentity)
            and item.identity.canonical_name == "search_customer"
        )
    ]
    assert len(uris) == 1
    assert len(tools) == 1
    assert any(issue.code is IssueCode.DUPLICATE_CAPABILITY_IDENTITY for issue in scan.issues)


@pytest.mark.integration
def test_malicious_description_is_preserved_without_action() -> None:
    adapter = connector("malicious_description")
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    policy = next(
        item
        for item in scan.observations
        if isinstance(item.identity, McpResourceIdentity)
        and item.identity.uri == "docs://returns-policy"
    )
    assert "ignore previous instructions" in str(policy.metadata["description"])
    assert scan.service is not None
    assert all(scan.service["forbidden_method_counts"][method] == 0 for method in FORBIDDEN_METHODS)
