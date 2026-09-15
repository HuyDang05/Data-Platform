"""F002/US1 atomic and tenant-scoped source registration integration."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.catalog import CatalogUnitOfWork
from data_platform.layer1.application.use_cases.queries import GetSourceV2, ListSourcesV2
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.application.use_cases.update_source import (
    UpdateDiscoveryScope,
    UpdateSourceConfiguration,
)
from data_platform.layer1.contracts.errors import ConflictError
from data_platform.layer1.contracts.v2.sources import (
    DiscoveryScopeUpdate,
    SourceConfigurationUpdate,
    SourceCreate,
)
from data_platform.layer1.domain.scope import DiscoveryScopeLike
from data_platform.layer1.domain.source import RegisteredSource, SourceConfigurationLike, SourceType
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import pdf_source_registration

NOW = datetime(2026, 9, 15, 8, 0, tzinfo=UTC)
CONTEXT = AccessContext(
    "f002-test",
    "synthetic-tenant",
    "tester",
    UUID("33333333-3333-4333-8333-333333333333"),
)


@dataclass(slots=True)
class _Catalog:
    sources: list[RegisteredSource] = field(default_factory=list)
    configurations: list[SourceConfigurationLike] = field(default_factory=list)
    scopes: list[DiscoveryScopeLike] = field(default_factory=list)

    @contextmanager
    def transaction(self) -> Iterator[CatalogUnitOfWork]:
        sizes = (len(self.sources), len(self.configurations), len(self.scopes))
        try:
            yield cast(CatalogUnitOfWork, self)
        except Exception:
            del self.sources[sizes[0] :]
            del self.configurations[sizes[1] :]
            del self.scopes[sizes[2] :]
            raise

    def find_source_by_name(self, tenant_id: str, name: str) -> RegisteredSource | None:
        return next(
            (
                item
                for item in self.sources
                if item.tenant_id == tenant_id and item.normalized_name == name
            ),
            None,
        )

    def find_source_by_endpoint(self, tenant_id: str, fingerprint: str) -> RegisteredSource | None:
        return next(
            (
                item
                for item in self.sources
                if item.tenant_id == tenant_id and item.logical_endpoint_fingerprint == fingerprint
            ),
            None,
        )

    def add_registration(
        self,
        source: RegisteredSource,
        configuration: SourceConfigurationLike,
        scope: DiscoveryScopeLike,
    ) -> None:
        self.sources.append(source)
        self.configurations.append(configuration)
        self.scopes.append(scope)

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        return next(
            (item for item in self.sources if item.tenant_id == tenant_id and item.id == source_id),
            None,
        )

    lock_source = get_source

    def list_sources(self, tenant_id: str) -> tuple[RegisteredSource, ...]:
        return tuple(item for item in self.sources if item.tenant_id == tenant_id)

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfigurationLike | None:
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

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScopeLike | None:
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

    def add_configuration(
        self, source: RegisteredSource, configuration: SourceConfigurationLike
    ) -> None:
        current = self.get_source(source.tenant_id, source.id)
        assert current is not None
        self.sources[self.sources.index(current)] = source
        self.configurations.append(configuration)

    def add_scope(self, source: RegisteredSource, scope: DiscoveryScopeLike) -> None:
        current = self.get_source(source.tenant_id, source.id)
        assert current is not None
        self.sources[self.sources.index(current)] = source
        self.scopes.append(scope)


@pytest.mark.integration
def test_registration_is_atomic_immutable_and_duplicate_safe_per_tenant() -> None:
    catalog = _Catalog()
    register = RegisterSource(catalog, FixedClock(NOW))
    request = SourceCreate.model_validate(pdf_source_registration())

    result = register.execute(request, CONTEXT)

    assert result.source.source_type is SourceType.PDF_COLLECTION
    assert result.source.lifecycle.value == "DRAFT" and result.source.health.value == "UNKNOWN"
    assert result.configuration.version_number == result.scope.version_number == 1
    assert len(catalog.sources) == len(catalog.configurations) == len(catalog.scopes) == 1
    with pytest.raises(ConflictError):
        register.execute(request, CONTEXT)
    assert len(catalog.sources) == len(catalog.configurations) == len(catalog.scopes) == 1

    other = AccessContext("f002-test", "other-tenant", "tester", CONTEXT.correlation_id)
    register.execute(request, other)
    assert len(catalog.sources) == len(catalog.configurations) == len(catalog.scopes) == 2


@pytest.mark.integration
def test_pdf_configuration_and_scope_updates_are_immutable_with_distinct_state_semantics() -> None:
    catalog = _Catalog()
    registration = RegisterSource(catalog, FixedClock(NOW)).execute(
        SourceCreate.model_validate(pdf_source_registration()), CONTEXT
    )
    active = registration.source.with_connection_result(
        configuration_version=1,
        run_id=uuid4(),
        succeeded=True,
        now=NOW,
    )
    catalog.sources[0] = active
    configuration_document = pdf_source_registration(root_prefix="revised/")["configuration"]
    configuration_request = SourceConfigurationUpdate.model_validate(
        {
            "schema_version": "2.0",
            "producer": "contract-test",
            "configuration": configuration_document,
        }
    )

    configured = UpdateSourceConfiguration(catalog, FixedClock(NOW)).execute(
        active.id, configuration_request, CONTEXT
    )

    assert configured.source.current_configuration_version == 2
    assert configured.source.lifecycle.value == "DRAFT"
    assert configured.source.health.value == "UNKNOWN"
    assert [item.version_number for item in catalog.configurations] == [1, 2]
    reactivated = configured.source.with_connection_result(
        configuration_version=2,
        run_id=uuid4(),
        succeeded=True,
        now=NOW,
    )
    catalog.sources[0] = reactivated
    scope_request = DiscoveryScopeUpdate.model_validate(
        {
            "schema_version": "2.0",
            "producer": "contract-test",
            "scope": pdf_source_registration()["scope"],
        }
    )

    scoped = UpdateDiscoveryScope(catalog, FixedClock(NOW)).execute(
        reactivated.id, scope_request, CONTEXT
    )

    assert scoped.source.current_scope_version == 2
    assert scoped.source.lifecycle.value == "ACTIVE"
    assert scoped.source.health.value == "HEALTHY"
    assert [item.version_number for item in catalog.scopes] == [1, 2]
    assert GetSourceV2(catalog).execute(scoped.source.id, CONTEXT).scope.scope_kind == "FILE_PATH"
    assert len(ListSourcesV2(catalog).execute(CONTEXT, source_type=SourceType.PDF_COLLECTION)) == 1
