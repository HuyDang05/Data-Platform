"""Provider-neutral ports. Implementations belong to a later infrastructure slice."""

from dataclasses import dataclass
from typing import Protocol

from data_platform.layer1.connector_adapters.domain.descriptors import AdapterBinding
from data_platform.layer1.connector_adapters.domain.errors import AdapterFailure
from data_platform.layer1.connector_adapters.domain.technical_metadata import TechnicalItem


@dataclass(frozen=True, slots=True)
class ValidationProviderFact:
    name: str
    status: str
    detail: str | None = None


class AdapterFactoryBinding(Protocol):
    @property
    def binding(self) -> AdapterBinding: ...


class TechnicalValidator(Protocol):
    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]: ...


class TechnicalDiscoverer(Protocol):
    def discover(self, cursor: str | None) -> tuple[tuple[TechnicalItem, ...], str | None]: ...


class ReaderCapabilityPort(Protocol):
    def supports(self, capability: str) -> bool: ...
