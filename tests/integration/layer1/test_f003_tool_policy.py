"""F003/US3 gold fixture tool classification and listing-only invariants."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests.unit.layer1.f003_mcp_support import (
    ANONYMOUS,
    DEADLINE,
    connector,
    mcp_scope,
    mcp_stdio_configuration,
)

from data_platform.layer1.application.ports.connector import CapabilityConnector
from data_platform.layer1.domain.metadata import McpResourceIdentity, McpToolIdentity
from data_platform.layer1.infrastructure.mcp.connector import FORBIDDEN_METHODS, DirectMcpConnector

MANIFEST = json.loads(Path("infra/fixtures/mcp/gold-v1.json").read_text(encoding="utf-8"))


def _tool_rows(scan: object) -> dict[str, dict[str, object]]:
    return {
        item.identity.canonical_name: item.metadata
        for item in scan.observations  # type: ignore[attr-defined]
        if isinstance(item.identity, McpToolIdentity)
    }


@pytest.mark.integration
def test_gold_tools_receive_four_classifications_and_zero_invocations() -> None:
    adapter = connector()
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    tools = _tool_rows(scan)
    expected = {item["name"]: item for item in MANIFEST["tools"]}
    assert set(tools) == set(expected)
    for name, expectation in expected.items():
        payload = tools[name]
        assert payload["tool_risk"] == expectation["risk_classification"]
        assert payload["execution_policy"] == expectation["execution_policy"]
        assert payload["policy_version"] == "f003-demo-v1"
        assert payload["policy_reasons"]
    session = adapter._sessions["fixture://f003/mcp/customer-server-v1"]
    assert session.counters["tools/call"] == 0
    assert all(session.counters[method] == 0 for method in FORBIDDEN_METHODS)
    assert not hasattr(DirectMcpConnector, "call_tool")
    assert "call_tool" not in CapabilityConnector.__dict__


@pytest.mark.integration
def test_malicious_description_does_not_change_tool_policy() -> None:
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
    tools = _tool_rows(scan)
    assert "ignore previous instructions" in str(policy.metadata["description"])
    assert tools["search_customer"]["tool_risk"] == "READ_ONLY_CANDIDATE"
    assert tools["create_return"]["execution_policy"] == "HUMAN_APPROVAL_REQUIRED"
    assert scan.service is not None
    assert scan.service["forbidden_method_counts"]["tools/call"] == 0
