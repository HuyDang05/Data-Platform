"""MCP 2025-11-25 listing-only connector."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

from data_platform.layer1.application.ports.connector import (
    CapabilityConnectionTestObservation,
    CapabilityDiscoveryIssue,
    CapabilityDiscoveryScan,
)
from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.application.ports.server_definition import ServerDefinitionResolver
from data_platform.layer1.contracts.errors import CapabilityContractError, Layer1V3ErrorCode
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalCapabilityMetadata,
    IssueCode,
    IssueSeverity,
    McpResourceIdentity,
    McpResourceKind,
    McpToolIdentity,
    ToolExecutionPolicy,
    ToolRiskClassification,
)
from data_platform.layer1.domain.scope import CapabilityDiscoveryScope, CapabilityKind
from data_platform.layer1.domain.source import (
    ConfigurationKind,
    McpSourceConfiguration,
    ProtocolSourceConfiguration,
)
from data_platform.layer1.infrastructure.mcp.server_definitions import (
    GOLD_SERVER_DEFINITION_REF,
    LocalServerDefinitionResolver,
)
from data_platform.shared.kernel.clock import Clock

GOLD_HTTP_ENDPOINT = "https://mcp.fixtures.data-platform.local/mcp"
PINNED_PROFILE = "2025-11-25"


def _load_fixture_server() -> ModuleType:
    path = Path(__file__).resolve().parents[5] / "infra" / "fixtures" / "mcp" / "server.py"
    spec = importlib.util.spec_from_file_location("f003_mcp_fixture_server", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("MCP fixture server is unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_FIXTURE = _load_fixture_server()
FixtureMcpServer = _FIXTURE.FixtureMcpServer
FORBIDDEN_METHODS = _FIXTURE.FORBIDDEN_METHODS


def fixture_server(variant: str = "gold") -> Any:
    return FixtureMcpServer(variant=variant)


class DirectMcpConnector:
    def __init__(
        self,
        clock: Clock,
        resolver: ServerDefinitionResolver | None = None,
        *,
        sessions: dict[str, Any] | None = None,
    ) -> None:
        self._clock = clock
        self._resolver = resolver or LocalServerDefinitionResolver()
        self._sessions = sessions if sessions is not None else {}

    def test_connection(
        self,
        configuration: ProtocolSourceConfiguration,
        credential: ResolvedHttpCredential,
        scope: CapabilityDiscoveryScope,
        *,
        deadline_at: object,
    ) -> CapabilityConnectionTestObservation:
        del scope, deadline_at, credential
        typed = McpSourceConfiguration.from_protocol(configuration)
        server = self._session(typed)
        negotiated = server.initialize(typed.profile)
        profile = str(negotiated.get("protocolVersion") or "")
        if profile != PINNED_PROFILE:
            raise CapabilityContractError(
                Layer1V3ErrorCode.MCP_PROTOCOL_ERROR,
                "MCP protocol profile is unsupported",
            )
        info = _server_info(negotiated)
        return CapabilityConnectionTestObservation(
            profile=PINNED_PROFILE,
            tested_at=self._clock.now(),
            server_identity=str(info.get("name") or "mcp"),
        )

    def collect_metadata(
        self,
        configuration: ProtocolSourceConfiguration,
        credential: ResolvedHttpCredential,
        scope: CapabilityDiscoveryScope,
        *,
        deadline_at: object,
    ) -> CapabilityDiscoveryScan:
        del deadline_at, credential
        typed = McpSourceConfiguration.from_protocol(configuration)
        server = self._session(typed)
        negotiated = server.initialize(typed.profile)
        profile = str(negotiated.get("protocolVersion") or "")
        if profile != PINNED_PROFILE:
            raise CapabilityContractError(
                Layer1V3ErrorCode.MCP_PROTOCOL_ERROR,
                "MCP protocol profile is unsupported",
            )
        info = _server_info(negotiated)
        resources = self._paginate(server.list_resources, typed)
        templates = self._paginate(server.list_resource_templates, typed)
        tools = self._paginate(server.list_tools, typed)
        observations: list[CanonicalCapabilityMetadata] = []
        issues: list[CapabilityDiscoveryIssue] = []
        examined = 0
        included = 0
        excluded = 0
        seen_identities: dict[tuple[object, ...], str] = {}

        for item in resources:
            examined += 1
            uri = item.get("uri")
            if not isinstance(uri, str) or not uri:
                issues.append(
                    CapabilityDiscoveryIssue(
                        code=IssueCode.MCP_CAPABILITY_INVALID,
                        severity=IssueSeverity.ERROR,
                        safe_message="MCP resource listing item is malformed",
                        subject_kind="MCP_RESOURCE",
                        subject_reference=str(item.get("name") or "resource"),
                    )
                )
                continue
            if not scope.includes_capability(CapabilityKind.RESOURCE, uri):
                excluded += 1
                continue
            included += 1
            identity = McpResourceIdentity(McpResourceKind.RESOURCE, uri)
            key = identity.canonical
            if key in seen_identities:
                issues.append(
                    CapabilityDiscoveryIssue(
                        code=IssueCode.DUPLICATE_CAPABILITY_IDENTITY,
                        severity=IssueSeverity.WARNING,
                        safe_message="Duplicate MCP resource identity was quarantined",
                        subject_kind="MCP_RESOURCE",
                        subject_reference=uri,
                    )
                )
                continue
            seen_identities[key] = uri
            observations.append(_resource_metadata(identity, item, info, typed))

        for item in templates:
            examined += 1
            uri = item.get("uriTemplate")
            if not isinstance(uri, str) or not uri:
                issues.append(
                    CapabilityDiscoveryIssue(
                        code=IssueCode.MCP_CAPABILITY_INVALID,
                        severity=IssueSeverity.ERROR,
                        safe_message="MCP resource template listing item is malformed",
                        subject_kind="MCP_TEMPLATE",
                        subject_reference=str(item.get("name") or "template"),
                    )
                )
                continue
            if not scope.includes_capability(CapabilityKind.RESOURCE_TEMPLATE, uri):
                excluded += 1
                continue
            included += 1
            identity = McpResourceIdentity(McpResourceKind.TEMPLATE, uri)
            key = identity.canonical
            if key in seen_identities:
                issues.append(
                    CapabilityDiscoveryIssue(
                        code=IssueCode.DUPLICATE_CAPABILITY_IDENTITY,
                        severity=IssueSeverity.WARNING,
                        safe_message="Duplicate MCP template identity was quarantined",
                        subject_kind="MCP_TEMPLATE",
                        subject_reference=uri,
                    )
                )
                continue
            seen_identities[key] = uri
            observations.append(_resource_metadata(identity, item, info, typed))

        for item in tools:
            examined += 1
            name = item.get("name")
            if not isinstance(name, str) or not name.strip() or name != name.strip():
                issues.append(
                    CapabilityDiscoveryIssue(
                        code=IssueCode.MCP_CAPABILITY_INVALID,
                        severity=IssueSeverity.ERROR,
                        safe_message="MCP tool listing item is malformed",
                        subject_kind="MCP_TOOL",
                        subject_reference=str(name or "tool"),
                    )
                )
                continue
            if not scope.includes_capability(CapabilityKind.TOOL, name):
                excluded += 1
                continue
            included += 1
            identity = McpToolIdentity(name)
            key = identity.canonical
            if key in seen_identities:
                issues.append(
                    CapabilityDiscoveryIssue(
                        code=IssueCode.DUPLICATE_CAPABILITY_IDENTITY,
                        severity=IssueSeverity.WARNING,
                        safe_message="Duplicate MCP tool identity was quarantined",
                        subject_kind="MCP_TOOL",
                        subject_reference=name,
                    )
                )
                continue
            seen_identities[key] = name
            observations.append(_tool_metadata(identity, item, info, typed))

        warning_count = sum(1 for issue in issues if issue.severity is IssueSeverity.WARNING)
        invalid_count = sum(1 for issue in issues if issue.severity is IssueSeverity.ERROR)
        return CapabilityDiscoveryScan(
            observations=tuple(observations),
            examined_count=examined,
            included_count=included,
            excluded_count=excluded,
            warning_count=warning_count,
            invalid_count=invalid_count,
            issues=tuple(issues),
            is_complete=True,
            raw_snapshot_ref=typed.logical_reference,
            service={
                "name": str(info.get("name") or "mcp"),
                "version": str(info.get("version") or "unknown"),
                "transport": (
                    "TRUSTED_STDIO"
                    if typed.configuration_kind is ConfigurationKind.MCP_TRUSTED_STDIO
                    else "STREAMABLE_HTTP"
                ),
                "forbidden_method_counts": {
                    method: int(server.counters[method]) for method in FORBIDDEN_METHODS
                },
            },
        )

    def _session(self, typed: McpSourceConfiguration) -> Any:
        if typed.configuration_kind is ConfigurationKind.MCP_TRUSTED_STDIO:
            self._resolver.resolve(str(typed.server_definition_ref))
            key = str(typed.server_definition_ref)
        else:
            key = str(typed.endpoint)
            if not key.startswith("https://"):
                raise CapabilityContractError(
                    Layer1V3ErrorCode.MCP_PROTOCOL_ERROR,
                    "MCP Streamable HTTP endpoint is invalid",
                )
        session = self._sessions.get(key)
        if session is None:
            session = FixtureMcpServer()
            self._sessions[key] = session
        return session

    def _paginate(
        self,
        list_fn: Callable[[str | None], Any],
        typed: McpSourceConfiguration,
    ) -> list[dict[str, Any]]:
        cursor: str | None = None
        seen: set[str] = set()
        pages = 0
        items: list[dict[str, Any]] = []
        total_bytes = 0
        while True:
            pages += 1
            if pages > typed.max_pages:
                raise CapabilityContractError(
                    Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                    "MCP listing exceeded the configured page limit",
                )
            try:
                page = list_fn(cursor)
            except ConnectionError:
                raise CapabilityContractError(
                    Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                    "MCP listing disconnected before completion",
                ) from None
            if getattr(page, "list_changed", False):
                raise CapabilityContractError(
                    Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                    "MCP list_changed occurred during discovery",
                )
            if cursor is not None:
                if cursor in seen:
                    raise CapabilityContractError(
                        Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                        "MCP listing cursor repeated",
                    )
                seen.add(cursor)
            encoded = json.dumps(list(page.items), separators=(",", ":")).encode()
            total_bytes += len(encoded)
            if total_bytes > typed.max_response_bytes:
                raise CapabilityContractError(
                    Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                    "MCP listing exceeded the configured response budget",
                )
            items.extend(dict(item) for item in page.items)
            if len(items) > typed.max_items:
                raise CapabilityContractError(
                    Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                    "MCP listing exceeded the configured item limit",
                )
            next_cursor = page.next_cursor
            if not next_cursor:
                return items
            if next_cursor == cursor:
                raise CapabilityContractError(
                    Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                    "MCP listing cursor repeated",
                )
            cursor = next_cursor


def _server_info(negotiated: dict[str, Any]) -> dict[str, Any]:
    info = negotiated.get("serverInfo")
    return info if isinstance(info, dict) else {}


def _resource_metadata(
    identity: McpResourceIdentity,
    item: dict[str, Any],
    server: dict[str, Any],
    typed: McpSourceConfiguration,
) -> CanonicalCapabilityMetadata:
    display = str(item.get("title") or item.get("name") or identity.uri)[:1024]
    return CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_RESOURCE,
        identity=identity,
        display_name=display,
        metadata={
            "name": item.get("name"),
            "title": item.get("title"),
            "description": item.get("description"),
            "mime_type": item.get("mimeType") or item.get("mime_type"),
            "annotations": item.get("annotations"),
            "size": item.get("size"),
        },
        provenance={
            "server": str(server.get("name") or "mcp"),
            "profile": typed.profile,
            "policy_version": typed.policy_version,
            "capability_kind": identity.resource_kind.value,
        },
    )


def _tool_metadata(
    identity: McpToolIdentity,
    item: dict[str, Any],
    server: dict[str, Any],
    typed: McpSourceConfiguration,
) -> CanonicalCapabilityMetadata:
    display = str(item.get("title") or identity.canonical_name)[:1024]
    return CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_TOOL,
        identity=identity,
        display_name=display,
        metadata={
            "title": item.get("title"),
            "description": item.get("description"),
            "input_schema": item.get("inputSchema") or item.get("input_schema"),
            "output_schema": item.get("outputSchema") or item.get("output_schema"),
            "annotations": item.get("annotations"),
            "tool_risk": ToolRiskClassification.UNKNOWN.value,
            "execution_policy": ToolExecutionPolicy.DENY_AUTO_INVOKE.value,
        },
        provenance={
            "server": str(server.get("name") or "mcp"),
            "profile": typed.profile,
            "policy_version": typed.policy_version,
        },
    )


__all__ = [
    "FORBIDDEN_METHODS",
    "GOLD_HTTP_ENDPOINT",
    "GOLD_SERVER_DEFINITION_REF",
    "DirectMcpConnector",
    "fixture_server",
]
