"""Trusted local MCP server-definition resolution boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class TrustedServerDefinition:
    executable: str
    arguments: tuple[str, ...] = ()
    environment_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.executable or any(character in self.executable for character in "\r\n"):
            raise ValueError("trusted server executable is invalid")


class ServerDefinitionResolver(Protocol):
    def resolve(self, server_definition_ref: str) -> TrustedServerDefinition: ...
