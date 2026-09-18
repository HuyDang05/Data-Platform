"""Shared F003/US2 MCP test helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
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
    ProtocolSourceConfiguration,
)
from data_platform.layer1.infrastructure.mcp.connector import DirectMcpConnector, fixture_server
from data_platform.layer1.infrastructure.mcp.server_definitions import (
    GOLD_SERVER_DEFINITION_REF,
    LocalServerDefinitionResolver,
)
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
DEADLINE = NOW + timedelta(minutes=5)
SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")
ANONYMOUS = ResolvedHttpCredential()
GOLD_HTTP_ENDPOINT = "https://mcp.fixtures.data-platform.local/mcp"


def mcp_stdio_configuration(
    source_id: UUID = SOURCE_ID, *, max_pages: int = 100
) -> ProtocolSourceConfiguration:
    return McpSourceConfiguration(
        configuration_kind=ConfigurationKind.MCP_TRUSTED_STDIO,
        profile="2025-11-25",
        endpoint=None,
        server_definition_ref=GOLD_SERVER_DEFINITION_REF,
        credential_ref=None,
        max_pages=max_pages,
        max_items=10_000,
        max_response_bytes=5_242_880,
        policy_version="f003-demo-v1",
    ).to_protocol(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        created_by="tester",
        created_at=NOW,
    )


def mcp_http_configuration(source_id: UUID = SOURCE_ID) -> ProtocolSourceConfiguration:
    return McpSourceConfiguration(
        configuration_kind=ConfigurationKind.MCP_STREAMABLE_HTTP,
        profile="2025-11-25",
        endpoint=GOLD_HTTP_ENDPOINT,
        server_definition_ref=None,
        credential_ref=None,
        max_pages=100,
        max_items=10_000,
        max_response_bytes=5_242_880,
        policy_version="f003-demo-v1",
    ).to_protocol(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        created_by="tester",
        created_at=NOW,
    )


def mcp_scope(source_id: UUID = SOURCE_ID) -> CapabilityDiscoveryScope:
    return CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        scope_kind=ScopeKind.MCP_CAPABILITY,
        rules=(
            CapabilityScopeRule(
                effect=ScopeEffect.ALLOW,
                capability_kinds=(
                    CapabilityKind.RESOURCE,
                    CapabilityKind.RESOURCE_TEMPLATE,
                    CapabilityKind.TOOL,
                ),
                identity_pattern="*",
            ),
            CapabilityScopeRule(
                effect=ScopeEffect.DENY,
                capability_kinds=(CapabilityKind.TOOL,),
                identity_pattern="admin_*",
            ),
        ),
        created_by="tester",
        created_at=NOW,
    )


def connector(
    variant: str = "gold",
    *,
    key: str = GOLD_SERVER_DEFINITION_REF,
) -> DirectMcpConnector:
    return DirectMcpConnector(
        FixedClock(NOW),
        LocalServerDefinitionResolver(),
        sessions={key: fixture_server(variant)},
    )
