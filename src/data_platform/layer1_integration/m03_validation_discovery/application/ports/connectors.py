"""Public M02 connector ports without native client types."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from data_platform.layer1_integration.m02_connector_adapters.contracts.v1 import (
    AdapterDescriptorV1,
    AdapterPinV1,
    ConnectorOperationV1,
    TechnicalValidationV1,
)

from ...contracts.v1 import TechnicalDiscoveryPageV1


@runtime_checkable
class ConnectorPort(Protocol):
    def resolve_exact(self, adapter: AdapterPinV1) -> AdapterDescriptorV1: ...
    def validate(self, operation: ConnectorOperationV1) -> TechnicalValidationV1: ...
    def discover(self, operation: ConnectorOperationV1) -> TechnicalDiscoveryPageV1: ...
    def close(self, operation_id: str) -> None: ...


class PostgreSQLConformancePort(Protocol):
    def assert_metadata_only(self, statements: tuple[str, ...]) -> None: ...
