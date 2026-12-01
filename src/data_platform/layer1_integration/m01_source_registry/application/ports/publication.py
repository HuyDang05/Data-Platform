"""M01-owned atomic source publication participant contract."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from data_platform.layer1_integration.m03_validation_discovery.contracts.v1 import (
    M03PublicationFactV1,
)


@dataclass(frozen=True, slots=True)
class SourcePublicationResult:
    source_id: UUID
    config_version_id: UUID
    upstream_revision: int
    changed: bool


class SourcePublicationParticipant(Protocol):
    def prepare(
        self, fact: M03PublicationFactV1, transaction: object
    ) -> SourcePublicationResult: ...
