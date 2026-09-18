"""F003/US2 MCP configuration, fingerprints and deny-wins scope."""

from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError
from tests.unit.layer1.f003_mcp_support import NOW, SOURCE_ID, mcp_scope

from data_platform.layer1.contracts.v3.sources import SourceCreate
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityKind,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    ConfigurationKind,
    McpSourceConfiguration,
    SourceType,
    capability_endpoint_fingerprint,
)


def _stdio(**overrides: object) -> McpSourceConfiguration:
    payload = {
        "configuration_kind": ConfigurationKind.MCP_TRUSTED_STDIO,
        "profile": "2025-11-25",
        "endpoint": None,
        "server_definition_ref": "fixture://f003/mcp/customer-server-v1",
        "credential_ref": None,
        "max_pages": 100,
        "max_items": 10_000,
        "max_response_bytes": 5_242_880,
        "policy_version": "f003-demo-v1",
        **overrides,
    }
    return McpSourceConfiguration(**payload)  # type: ignore[arg-type]


@pytest.mark.unit
def test_streamable_http_requires_https_and_pinned_profile() -> None:
    http = McpSourceConfiguration(
        configuration_kind=ConfigurationKind.MCP_STREAMABLE_HTTP,
        profile="2025-11-25",
        endpoint="https://mcp.fixtures.data-platform.local/mcp",
        server_definition_ref=None,
        credential_ref=None,
        max_pages=10,
        max_items=100,
        max_response_bytes=1024,
        policy_version="f003-demo-v1",
    )
    fingerprint = capability_endpoint_fingerprint(
        SourceType.MCP,
        ConfigurationKind.MCP_STREAMABLE_HTTP,
        "https://mcp.fixtures.data-platform.local/mcp",
        "2025-11-25",
    )
    protocol = http.to_protocol(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        created_by="tester",
        created_at=NOW,
    )
    assert http.profile == "2025-11-25"
    assert protocol.endpoint_fingerprint == fingerprint
    assert len(fingerprint) == 64
    with pytest.raises(ValueError):
        McpSourceConfiguration(
            configuration_kind=ConfigurationKind.MCP_STREAMABLE_HTTP,
            profile="2025-11-25",
            endpoint="http://mcp.fixtures.data-platform.local/mcp",
            server_definition_ref=None,
            credential_ref=None,
            max_pages=10,
            max_items=100,
            max_response_bytes=1024,
            policy_version="f003-demo-v1",
        )


@pytest.mark.unit
def test_trusted_stdio_rejects_shell_strings_and_zero_limits() -> None:
    with pytest.raises(ValueError):
        _stdio(server_definition_ref="python -m mcp | cat")
    with pytest.raises(ValueError):
        _stdio(server_definition_ref="bash -c 'rm -rf /'")
    with pytest.raises(ValueError):
        _stdio(max_pages=0)
    document = {
        "schema_version": "3.0",
        "producer": "developer-cli",
        "source_type": "MCP",
        "name": "bad-shell",
        "owner": "data-engineering",
        "configuration": {
            "configuration_kind": "MCP_TRUSTED_STDIO",
            "protocol_profile": "2025-11-25",
            "server_definition_ref": "python; rm",
            "limits": {"max_pages": 1, "max_items": 1, "max_response_bytes": 16},
            "policy_version": "f003-demo-v1",
        },
        "scope": {
            "scope_kind": "MCP_CAPABILITY",
            "rules": [{"effect": "ALLOW", "capability_kinds": ["TOOL"]}],
        },
    }
    with pytest.raises(ValidationError):
        SourceCreate.model_validate(document)


@pytest.mark.unit
def test_mcp_scope_deny_wins_and_stable_fingerprint() -> None:
    scope = mcp_scope()
    assert scope.includes_capability(CapabilityKind.TOOL, "search_customer")
    assert not scope.includes_capability(CapabilityKind.TOOL, "admin_wipe")
    other = CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        scope_kind=ScopeKind.MCP_CAPABILITY,
        rules=tuple(reversed(scope.rules)),
        created_by="tester",
        created_at=NOW,
        scope_id=uuid4(),
    )
    assert other.fingerprint == scope.fingerprint
    deny_only_overlap = CapabilityScopeRule(
        effect=ScopeEffect.DENY,
        capability_kinds=(CapabilityKind.RESOURCE,),
        identity_pattern="docs://returns-policy",
    )
    mixed = CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=2,
        scope_kind=ScopeKind.MCP_CAPABILITY,
        rules=(*scope.rules, deny_only_overlap),
        created_by="tester",
        created_at=NOW,
    )
    assert mixed.includes_capability(CapabilityKind.RESOURCE, "crm://customers/{id}")
    assert not mixed.includes_capability(CapabilityKind.RESOURCE, "docs://returns-policy")
