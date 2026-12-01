"""Capability-gated adapters for future public query-preparation producers."""

from collections.abc import Callable
from dataclasses import dataclass

from ..application.ports import (
    PreparationCapability,
    PreparedQuery,
)
from ..domain.errors import DependencyError, ReasonCode, Retryability
from ..domain.values import QueryData


@dataclass(frozen=True, slots=True)
class UnavailablePreparationAdapter:
    safe_reason: str = "query preparation contract is not accepted"

    def prepare(self, query: QueryData, capability: PreparationCapability) -> PreparedQuery:
        del query, capability
        raise DependencyError(
            ReasonCode.PREPARATION_NOT_READY,
            self.safe_reason,
            Retryability.AFTER_DEPENDENCY_READY,
        )


@dataclass(frozen=True, slots=True)
class ContractPreparationAdapter:
    producer: Callable[[QueryData, PreparationCapability], PreparedQuery]
    accepted_contract_checksum: str
    enabled: bool = False

    def prepare(self, query: QueryData, capability: PreparationCapability) -> PreparedQuery:
        if not self.enabled or capability.producer.checksum != self.accepted_contract_checksum:
            raise DependencyError(
                ReasonCode.PREPARATION_NOT_READY,
                "query preparation capability is not accepted",
                Retryability.AFTER_DEPENDENCY_READY,
            )
        return self.producer(query, capability)


__all__ = ["ContractPreparationAdapter", "UnavailablePreparationAdapter"]
