"""Public M01 snapshot and projection ports consumed by M03."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from ...contracts.v1 import (
    M03PublicationFactV1,
    ObservedHealthV1,
    OperationalSourceConfigV1,
)


@dataclass(frozen=True, slots=True)
class SourceConfigSnapshot:
    organization_id: str
    source_id: UUID
    config_version_id: UUID
    config_hash: str
    lifecycle: str
    source_type: str
    upstream_revision: int


class SourceRegistryPort(Protocol):
    def snapshot(self, source_id: UUID, config_version_id: UUID) -> SourceConfigSnapshot: ...
    def project_health(self, observation: ObservedHealthV1) -> None: ...

    def operational_config(
        self, source_id: UUID, config_version_id: UUID
    ) -> OperationalSourceConfigV1: ...


class OperationalSourceRegistryPort(Protocol):
    def operational_config(
        self, source_id: UUID, config_version_id: UUID
    ) -> OperationalSourceConfigV1: ...


class SourcePublicationParticipant(Protocol):
    def prepare(self, fact: M03PublicationFactV1, transaction: object) -> object: ...
