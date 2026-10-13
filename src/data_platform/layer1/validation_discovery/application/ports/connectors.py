"""Public M02 connector ports without native client types."""

from __future__ import annotations

from typing import Any, Protocol

from ...contracts.v1 import TechnicalDiscoveryPageV1
from ...domain.values import AdapterSnapshot


class ConnectorPort(Protocol):
    def resolve_exact(self, adapter: AdapterSnapshot) -> dict[str, Any]: ...
    def validate(self, operation: dict[str, Any]) -> dict[str, Any]: ...
    def discover(self, operation: dict[str, Any]) -> TechnicalDiscoveryPageV1: ...
    def close(self, operation_id: str) -> None: ...


class PostgreSQLConformancePort(Protocol):
    def assert_metadata_only(self, statements: tuple[str, ...]) -> None: ...
