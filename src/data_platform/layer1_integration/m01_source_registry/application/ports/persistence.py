"""Persistence ports owned by the M01 application layer."""

from __future__ import annotations

from collections.abc import Sequence
from types import TracebackType
from typing import Protocol
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.models import (
    ArchiveConfirmationRecord,
    CommandReceipt,
)
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    AuditProjection,
    SourceFilter,
    SourcePage,
    SourceProjection,
)
from data_platform.layer1_integration.m01_source_registry.domain.events import (
    AuditFact,
    HealthProjection,
    OutboxFact,
    RevokeOutcomeProjection,
)
from data_platform.layer1_integration.m01_source_registry.domain.source import LogicalSource


class SourceRepository(Protocol):
    def key_exists(self, organization_id: str, source_key: str) -> bool: ...
    def add(self, source: LogicalSource) -> None: ...
    def get(
        self, organization_id: str, source_id: UUID, *, for_update: bool = False
    ) -> LogicalSource | None: ...
    def save(self, source: LogicalSource) -> None: ...


class SourceQueryRepository(Protocol):
    def get_projection(self, organization_id: str, source_id: UUID) -> SourceProjection | None: ...
    def list_sources(self, filters: SourceFilter) -> SourcePage: ...
    def config_history(
        self, organization_id: str, source_id: UUID
    ) -> Sequence[dict[str, object]]: ...
    def audit_history(self, organization_id: str, source_id: UUID) -> Sequence[AuditProjection]: ...


class CommandReceiptStore(Protocol):
    def get(self, organization_id: str, command_kind: str, key: str) -> CommandReceipt | None: ...
    def add(self, receipt: CommandReceipt) -> None: ...


class AuditStore(Protocol):
    def append(self, fact: AuditFact) -> None: ...


class OutboxStore(Protocol):
    def append(self, fact: OutboxFact) -> None: ...


class ArchiveConfirmationStore(Protocol):
    def add(self, record: ArchiveConfirmationRecord) -> None: ...
    def consume(
        self,
        organization_id: str,
        source_id: UUID,
        token_digest: str,
        principal_id: str,
    ) -> ArchiveConfirmationRecord | None: ...


class ExternalProjectionStore(Protocol):
    def upsert_health(self, projection: HealthProjection) -> None: ...
    def upsert_revoke_outcome(self, projection: RevokeOutcomeProjection) -> None: ...


class UnitOfWork(Protocol):
    sources: SourceRepository
    queries: SourceQueryRepository
    receipts: CommandReceiptStore
    audit: AuditStore
    outbox: OutboxStore
    confirmations: ArchiveConfirmationStore
    projections: ExternalProjectionStore

    def __enter__(self) -> UnitOfWork: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> UnitOfWork: ...
