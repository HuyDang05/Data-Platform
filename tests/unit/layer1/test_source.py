"""US1 source registration application tests (AC-001 through AC-003)."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogUnitOfWork, OperationClaim
from data_platform.layer1.application.use_cases.queries import GetSource, ListSources
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    ConflictError,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.sources import SourceCreate
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalAssetCandidate,
    DataAsset,
    MetadataVersion,
    ObservationStatus,
)
from data_platform.layer1.domain.operation import OperationRequest, OperationRun, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import source_registration

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
CONTEXT = AccessContext(
    environment_id="f001-test",
    tenant_id="synthetic-tenant",
    actor_id="local-developer",
    correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
)


@dataclass(slots=True)
class InMemoryCatalog:
    sources: list[RegisteredSource] = field(default_factory=list)
    configurations: list[SourceConfiguration] = field(default_factory=list)
    scopes: list[DiscoveryScope] = field(default_factory=list)

    @contextmanager
    def transaction(self) -> Iterator[CatalogUnitOfWork]:
        snapshot = (len(self.sources), len(self.configurations), len(self.scopes))
        try:
            yield cast(CatalogUnitOfWork, self)
        except Exception:
            del self.sources[snapshot[0] :]
            del self.configurations[snapshot[1] :]
            del self.scopes[snapshot[2] :]
            raise

    def add_registration(
        self,
        source: RegisteredSource,
        configuration: SourceConfiguration,
        scope: DiscoveryScope,
    ) -> None:
        self.sources.append(source)
        self.configurations.append(configuration)
        self.scopes.append(scope)

    def find_source_by_name(self, tenant_id: str, normalized_name: str) -> RegisteredSource | None:
        return next(
            (
                source
                for source in self.sources
                if source.tenant_id == tenant_id and source.normalized_name == normalized_name
            ),
            None,
        )

    def find_source_by_endpoint(
        self, tenant_id: str, endpoint_fingerprint: str
    ) -> RegisteredSource | None:
        return next(
            (
                source
                for source in self.sources
                if source.tenant_id == tenant_id
                and source.logical_endpoint_fingerprint == endpoint_fingerprint
            ),
            None,
        )

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        return next(
            (
                source
                for source in self.sources
                if source.tenant_id == tenant_id and source.id == source_id
            ),
            None,
        )

    lock_source = get_source

    def list_sources(self, tenant_id: str) -> Sequence[RegisteredSource]:
        return tuple(source for source in self.sources if source.tenant_id == tenant_id)

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfiguration | None:
        return next(
            (
                item
                for item in self.configurations
                if item.tenant_id == tenant_id
                and item.source_id == source_id
                and item.version_number == version
            ),
            None,
        )

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScope | None:
        return next(
            (
                item
                for item in self.scopes
                if item.tenant_id == tenant_id
                and item.source_id == source_id
                and item.version_number == version
            ),
            None,
        )

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None:
        raise NotImplementedError

    def add_configuration(
        self, source: RegisteredSource, configuration: SourceConfiguration
    ) -> None:
        raise NotImplementedError

    def add_scope(self, source: RegisteredSource, scope: DiscoveryScope) -> None:
        raise NotImplementedError

    def add_operation_request(self, request: OperationRequest) -> None:
        raise NotImplementedError

    def get_operation_request(
        self,
        tenant_id: str,
        source_id: UUID,
        operation_type: OperationType,
        idempotency_key: str,
    ) -> OperationRequest | None:
        raise NotImplementedError

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None:
        raise NotImplementedError

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType
    ) -> OperationRun | None:
        raise NotImplementedError

    def record_dispatch(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        confirmed: bool,
        attempts: int,
        now: datetime,
    ) -> OperationRun:
        raise NotImplementedError

    def claim_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        source_id: UUID,
        operation_type: OperationType,
        request_fingerprint: str,
        execution_token: UUID,
        now: datetime,
        max_attempts: int,
    ) -> OperationClaim:
        raise NotImplementedError

    def requeue_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        now: datetime,
    ) -> bool:
        raise NotImplementedError

    def complete_connection_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> bool:
        raise NotImplementedError

    def complete_connection_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool:
        raise NotImplementedError

    def publish_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        candidates: Sequence[CanonicalAssetCandidate],
        now: datetime,
    ) -> OperationRun | None:
        raise NotImplementedError

    def complete_discovery_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool:
        raise NotImplementedError

    def list_assets(
        self,
        tenant_id: str,
        source_id: UUID | None = None,
        asset_type: AssetType | None = None,
        observation_status: ObservationStatus | None = None,
        validation_status: object | None = None,
        tool_risk: object | None = None,
        execution_policy: object | None = None,
    ) -> Sequence[DataAsset]:
        raise NotImplementedError

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None:
        raise NotImplementedError

    def get_current_version(
        self, tenant_id: str, asset_id: UUID, version_id: UUID
    ) -> MetadataVersion | None:
        raise NotImplementedError

    def list_versions(self, tenant_id: str, asset_id: UUID) -> Sequence[MetadataVersion]:
        raise NotImplementedError


@pytest.mark.unit
def test_registration_creates_one_atomic_draft_aggregate_with_normalized_identities() -> None:
    catalog = InMemoryCatalog()
    register = RegisterSource(catalog, FixedClock(NOW))

    result = register.execute(SourceCreate.model_validate(source_registration()), CONTEXT)

    assert result.source.display_name == "crm-demo"
    assert result.source.normalized_name == "crm-demo"
    assert result.source.lifecycle.value == "DRAFT"
    assert result.source.health.value == "UNKNOWN"
    assert result.configuration.version_number == 1
    assert result.scope.version_number == 1
    assert result.source.id == result.configuration.source_id == result.scope.source_id
    assert result.source.logical_endpoint_fingerprint == result.configuration.endpoint_fingerprint
    assert (len(catalog.sources), len(catalog.configurations), len(catalog.scopes)) == (1, 1, 1)


@pytest.mark.unit
def test_same_tenant_normalized_name_or_logical_endpoint_is_a_conflict() -> None:
    catalog = InMemoryCatalog()
    register = RegisterSource(catalog, FixedClock(NOW))
    first = SourceCreate.model_validate(source_registration(name="CRM Demo"))
    register.execute(first, CONTEXT)

    with pytest.raises(ConflictError) as duplicate_name:
        register.execute(
            SourceCreate.model_validate(
                source_registration(name="  crm demo  ", host="different-db")
            ),
            CONTEXT,
        )
    assert duplicate_name.value.details == {"field": "name"}

    with pytest.raises(ConflictError) as duplicate_endpoint:
        register.execute(
            SourceCreate.model_validate(source_registration(name="Other", host="CRM-DB.")),
            CONTEXT,
        )
    assert duplicate_endpoint.value.details == {"field": "configuration"}
    assert len(catalog.sources) == 1


@pytest.mark.unit
def test_uniqueness_boundary_is_tenant_scoped() -> None:
    catalog = InMemoryCatalog()
    register = RegisterSource(catalog, FixedClock(NOW))
    request = SourceCreate.model_validate(source_registration())

    register.execute(request, CONTEXT)
    other_context = AccessContext(
        CONTEXT.environment_id,
        "alternate-tenant",
        CONTEXT.actor_id,
        CONTEXT.correlation_id,
    )
    register.execute(request, other_context)

    assert [source.tenant_id for source in catalog.sources] == [
        "synthetic-tenant",
        "alternate-tenant",
    ]


@pytest.mark.unit
def test_domain_validation_failure_rolls_back_without_partial_registration() -> None:
    catalog = InMemoryCatalog()
    register = RegisterSource(catalog, FixedClock(NOW))
    request = SourceCreate.model_validate(source_registration(name="   "))

    with pytest.raises(ConfigurationError) as error:
        register.execute(request, CONTEXT)

    assert error.value.details == {"field": "name"}
    assert (catalog.sources, catalog.configurations, catalog.scopes) == ([], [], [])


@pytest.mark.unit
def test_source_queries_project_current_versions_and_conceal_other_tenants() -> None:
    catalog = InMemoryCatalog()
    registration = RegisterSource(catalog, FixedClock(NOW)).execute(
        SourceCreate.model_validate(source_registration()), CONTEXT
    )

    listed = ListSources(catalog).execute(CONTEXT)
    detail = GetSource(catalog).execute(registration.source.id, CONTEXT)

    assert listed == (detail.source,)
    assert detail.configuration.version == 1
    assert detail.scope.version == 1
    assert detail.source.latest_connection_run_id is None
    assert detail.source.latest_discovery_run_id is None
    assert detail.configuration.credential_ref == "local://crm-demo"

    other_context = AccessContext(
        CONTEXT.environment_id,
        "alternate-tenant",
        CONTEXT.actor_id,
        CONTEXT.correlation_id,
    )
    assert ListSources(catalog).execute(other_context) == ()
    with pytest.raises(ResourceNotFoundError):
        GetSource(catalog).execute(registration.source.id, other_context)
