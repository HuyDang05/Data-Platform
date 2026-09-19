"""Reference-only operation publication boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from data_platform.layer1.domain.operation import OperationRun


@dataclass(frozen=True, slots=True)
class DispatchOutcome:
    confirmed: bool
    attempts: int


@dataclass(frozen=True, slots=True)
class OperationPublication:
    run: OperationRun
    environment_id: str
    idempotency_key: str
    document_asset_id: UUID | None = None
    document_asset_version: int | None = None
    content_checksum: str | None = None
    indexing_policy_version: str | None = None


class OperationPublisher(Protocol):
    def publish(self, publication: OperationPublication) -> DispatchOutcome: ...
