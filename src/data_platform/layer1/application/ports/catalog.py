"""Persistence boundary for the Layer 1 operational catalog."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import AbstractContextManager
from typing import Protocol
from uuid import UUID

from data_platform.layer1.domain.metadata import DataAsset, MetadataVersion
from data_platform.layer1.domain.operation import OperationRequest, OperationRun, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration


class CatalogUnitOfWork(Protocol):
    """Tenant-preserving operations available inside one atomic transaction."""

    def add_registration(
        self,
        source: RegisteredSource,
        configuration: SourceConfiguration,
        scope: DiscoveryScope,
    ) -> None: ...

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None: ...

    def lock_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None: ...

    def list_sources(self, tenant_id: str) -> Sequence[RegisteredSource]: ...

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfiguration | None: ...

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScope | None: ...

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None: ...

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None: ...

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType
    ) -> OperationRun | None: ...

    def list_assets(self, tenant_id: str, source_id: UUID | None = None) -> Sequence[DataAsset]: ...

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None: ...

    def list_versions(self, tenant_id: str, asset_id: UUID) -> Sequence[MetadataVersion]: ...


class CatalogRepository(Protocol):
    """Create explicit transactions; callers never receive a framework session."""

    def transaction(self) -> AbstractContextManager[CatalogUnitOfWork]: ...
