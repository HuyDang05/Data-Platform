"""Exact, fail-closed registry for executable connector runtimes."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from ..domain.descriptors import AdapterDescriptor, AdapterPin


class ConnectorRuntimeUnavailable(RuntimeError):
    """Safe failure raised before any provider call can occur."""

    code = "L1-CONNECTOR-NOT-AVAILABLE"
    status = 503

    def __init__(self, connector_key: str) -> None:
        super().__init__(f"connector runtime is not available: {connector_key}")
        self.connector_key = connector_key


class RuntimeFactory(Protocol):
    def create(self, config: object, credential: object) -> object: ...


@dataclass(frozen=True, slots=True)
class ConnectorRuntimeBinding:
    connector_key: str
    descriptor: AdapterDescriptor
    config_schema_version: str
    parse_configuration: Callable[[Mapping[str, Any]], object]
    resolve_credential: Callable[[object], object]
    runtime_factory: RuntimeFactory
    policy_version: str
    cleanup: Callable[[object], None]
    executable: bool = True

    def __post_init__(self) -> None:
        values = (
            self.connector_key,
            self.config_schema_version,
            self.policy_version,
            self.descriptor.key,
            self.descriptor.version,
            self.descriptor.checksum,
        )
        if not all(value.strip() for value in values):
            raise ValueError("runtime binding identity must be complete")
        if self.config_schema_version not in self.descriptor.supported_config_versions:
            raise ValueError("runtime config schema is not supported by the adapter descriptor")


class ConnectorRuntimeRegistry:
    """Resolve one reviewed runtime by connector plus immutable adapter pin."""

    def __init__(self, bindings: Iterable[ConnectorRuntimeBinding]) -> None:
        by_connector: dict[str, ConnectorRuntimeBinding] = {}
        by_exact: dict[tuple[str, str, str, str], ConnectorRuntimeBinding] = {}
        for binding in bindings:
            if binding.connector_key in by_connector:
                raise ValueError("duplicate connector runtime binding")
            exact = (
                binding.connector_key,
                binding.descriptor.key,
                binding.descriptor.version,
                binding.descriptor.checksum,
            )
            if exact in by_exact:
                raise ValueError("duplicate exact adapter runtime binding")
            by_connector[binding.connector_key] = binding
            by_exact[exact] = binding
        self._by_connector = by_connector
        self._by_exact = by_exact

    def bindings(self) -> tuple[ConnectorRuntimeBinding, ...]:
        return tuple(self._by_connector[key] for key in sorted(self._by_connector))

    def for_connector(self, connector_key: str) -> ConnectorRuntimeBinding:
        binding = self._by_connector.get(connector_key)
        if (
            binding is None
            or not binding.executable
            or binding.descriptor.status.value != "ENABLED"
        ):
            raise ConnectorRuntimeUnavailable(connector_key)
        return binding

    def resolve_exact(self, connector_key: str, pin: AdapterPin) -> ConnectorRuntimeBinding:
        binding = self._by_exact.get((connector_key, pin.key, pin.version, pin.checksum))
        if (
            binding is None
            or not binding.executable
            or binding.descriptor.status.value != "ENABLED"
        ):
            raise ConnectorRuntimeUnavailable(connector_key)
        return binding

    def create_runtime(self, binding: ConnectorRuntimeBinding, config: object) -> object:
        credential = binding.resolve_credential(config)
        return binding.runtime_factory.create(config, credential)


__all__ = [
    "ConnectorRuntimeBinding",
    "ConnectorRuntimeRegistry",
    "ConnectorRuntimeUnavailable",
    "RuntimeFactory",
]
