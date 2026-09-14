"""US3 immutable current and pinned discovery-scope workflow tests."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.use_cases.update_source import (
    LoadPinnedDiscoveryScope,
    UpdateDiscoveryScope,
)
from data_platform.layer1.contracts.errors import ConfigurationError, ResourceNotFoundError
from data_platform.layer1.contracts.sources import DiscoveryScopeInput
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import (
    RegisteredSource,
    SourceConfiguration,
    SourceHealth,
    SourceLifecycle,
    SslMode,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import source_registration

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CONTEXT = AccessContext(
    "f001-test",
    "synthetic-tenant",
    "local-developer",
    UUID("33333333-3333-4333-8333-333333333333"),
)


@dataclass(slots=True)
class ScopeCatalog:
    source: RegisteredSource
    configuration: SourceConfiguration
    scopes: dict[int, DiscoveryScope]

    @contextmanager
    def transaction(self) -> Iterator[ScopeCatalog]:
        yield self

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        if self.source.tenant_id == tenant_id and self.source.id == source_id:
            return self.source
        return None

    lock_source = get_source

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfiguration | None:
        if (
            self.configuration.tenant_id == tenant_id
            and self.configuration.source_id == source_id
            and self.configuration.version_number == version
        ):
            return self.configuration
        return None

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScope | None:
        scope = self.scopes.get(version)
        if scope is not None and scope.tenant_id == tenant_id and scope.source_id == source_id:
            return scope
        return None

    def add_scope(self, source: RegisteredSource, scope: DiscoveryScope) -> None:
        self.source = source
        self.scopes[scope.version_number] = scope


def _catalog() -> ScopeCatalog:
    configuration = SourceConfiguration.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        host="crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.DISABLE,
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id=CONTEXT.tenant_id,
        name="CRM Demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
    ).with_connection_result(
        configuration_version=1,
        run_id=RUN_ID,
        succeeded=True,
        now=NOW,
    )
    initial = DiscoveryScope.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,)),),
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )
    return ScopeCatalog(source, configuration, {1: initial})


def _scope_input(*, denied_name: str) -> DiscoveryScopeInput:
    document = cast(dict[str, object], source_registration()["scope"])
    rules = cast(list[dict[str, object]], document["rules"])
    rules[1]["object_pattern"] = denied_name
    return DiscoveryScopeInput.model_validate(document)


@pytest.mark.integration
def test_scope_update_increments_current_pointer_without_invalidating_connection_gate() -> None:
    catalog = _catalog()
    repository = cast(CatalogRepository, catalog)

    result = UpdateDiscoveryScope(repository, FixedClock(NOW + timedelta(seconds=1))).execute(
        SOURCE_ID, _scope_input(denied_name="audit_*"), CONTEXT
    )

    assert result.scope.version_number == 2
    assert result.source.current_scope_version == 2
    assert result.source.current_configuration_version == 1
    assert result.source.lifecycle is SourceLifecycle.ACTIVE
    assert result.source.health is SourceHealth.HEALTHY
    assert catalog.scopes[1].version_number == 1
    assert catalog.scopes[1].fingerprint != result.scope.fingerprint


@pytest.mark.integration
def test_run_pinned_scope_remains_immutable_while_new_runs_see_latest_scope() -> None:
    catalog = _catalog()
    repository = cast(CatalogRepository, catalog)
    pinned_run = OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )
    original = catalog.scopes[1]
    result = UpdateDiscoveryScope(repository, FixedClock(NOW + timedelta(seconds=1))).execute(
        SOURCE_ID, _scope_input(denied_name="audit_*"), CONTEXT
    )

    loaded = LoadPinnedDiscoveryScope(repository).execute(
        SOURCE_ID, cast(int, pinned_run.scope_version), CONTEXT
    )

    assert loaded is original
    assert loaded.version_number == pinned_run.scope_version == 1
    assert result.scope.version_number == catalog.source.current_scope_version == 2
    assert result.scope.includes("public", "customer", ObjectType.TABLE)
    assert not result.scope.includes("public", "audit_log", ObjectType.TABLE)


@pytest.mark.integration
def test_pinned_scope_lookup_conceals_other_tenants() -> None:
    catalog = _catalog()
    other = AccessContext(
        CONTEXT.environment_id,
        "alternate-tenant",
        CONTEXT.actor_id,
        CONTEXT.correlation_id,
    )

    with pytest.raises(ResourceNotFoundError):
        LoadPinnedDiscoveryScope(cast(CatalogRepository, catalog)).execute(SOURCE_ID, 1, other)
    with pytest.raises(ConfigurationError, match="Pinned discovery scope"):
        LoadPinnedDiscoveryScope(cast(CatalogRepository, catalog)).execute(SOURCE_ID, 99, CONTEXT)
