"""Allowlisted trusted MCP server definitions without shell strings."""

from __future__ import annotations

from data_platform.layer1.application.ports.server_definition import (
    ServerDefinitionResolver,
    TrustedServerDefinition,
)
from data_platform.layer1.contracts.errors import ConfigurationError
from data_platform.layer1.domain.source import _reject_shell_reference

GOLD_SERVER_DEFINITION_REF = "fixture://f003/mcp/customer-server-v1"

_ALLOWED: dict[str, TrustedServerDefinition] = {
    GOLD_SERVER_DEFINITION_REF: TrustedServerDefinition(
        executable="python",
        arguments=("-c", "fixture-mcp-customer-server-v1"),
    )
}


class LocalServerDefinitionResolver:
    """Map opaque refs to pinned definitions; never accept a command line."""

    def resolve(self, server_definition_ref: str) -> TrustedServerDefinition:
        try:
            reference = _reject_shell_reference(server_definition_ref)
        except ValueError as error:
            raise ConfigurationError(
                str(error), details={"field": "server_definition_ref"}
            ) from None
        definition = _ALLOWED.get(reference)
        if definition is None:
            raise ConfigurationError(
                "Server definition reference is not allowlisted",
                details={"field": "server_definition_ref"},
            )
        return definition


def default_server_definition_resolver() -> ServerDefinitionResolver:
    return LocalServerDefinitionResolver()
