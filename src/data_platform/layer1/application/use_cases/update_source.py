"""Immutable source configuration updates."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    ConflictError,
    InternalLayer1Error,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.sources import DiscoveryScopeInput, SourceConfigurationInput
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import (
    RegisteredSource,
    SourceConfiguration,
    SourceType,
    SslMode,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class SourceConfigurationUpdate:
    source: RegisteredSource
    configuration: SourceConfiguration
    scope: DiscoveryScope


@dataclass(frozen=True, slots=True)
class SourceScopeUpdate:
    source: RegisteredSource
    configuration: SourceConfiguration
    scope: DiscoveryScope


class UpdateSourceConfiguration:
    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def execute(
        self,
        source_id: UUID,
        request: SourceConfigurationInput,
        context: AccessContext,
    ) -> SourceConfigurationUpdate:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            source = unit.lock_source(context.tenant_id, source_id)
            if source is None or source.source_type is not SourceType.POSTGRESQL:
                raise ResourceNotFoundError("Source not found")
            try:
                configuration = SourceConfiguration.create(
                    tenant_id=context.tenant_id,
                    source_id=source.id,
                    version_number=source.current_configuration_version + 1,
                    host=request.host,
                    port=request.port,
                    database_name=request.database_name,
                    credential_ref=request.credential_ref,
                    ssl_mode=SslMode(request.ssl_mode),
                    created_by=context.actor_id,
                    created_at=now,
                )
                updated = source.with_configuration(configuration, now=now)
            except ValueError as error:
                raise ConfigurationError(str(error), details={"field": "configuration"}) from None
            duplicate = unit.find_source_by_endpoint(
                context.tenant_id, configuration.endpoint_fingerprint
            )
            if duplicate is not None and duplicate.id != source.id:
                raise ConflictError(
                    "A source with this logical endpoint already exists",
                    details={"field": "configuration"},
                )
            scope = unit.get_scope(context.tenant_id, source.id, source.current_scope_version)
            if not isinstance(scope, DiscoveryScope):
                raise InternalLayer1Error("Source registry is incomplete")
            unit.add_configuration(updated, configuration)
            return SourceConfigurationUpdate(updated, configuration, scope)


class UpdateDiscoveryScope:
    """Create the next immutable scope without invalidating the connection gate."""

    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def execute(
        self,
        source_id: UUID,
        request: DiscoveryScopeInput,
        context: AccessContext,
    ) -> SourceScopeUpdate:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            source = unit.lock_source(context.tenant_id, source_id)
            if source is None or source.source_type is not SourceType.POSTGRESQL:
                raise ResourceNotFoundError("Source not found")
            try:
                scope = DiscoveryScope.create(
                    tenant_id=context.tenant_id,
                    source_id=source.id,
                    version_number=source.current_scope_version + 1,
                    rules=tuple(
                        ScopeRule(
                            effect=ScopeEffect(rule.effect),
                            schema_pattern=rule.schema_pattern,
                            object_pattern=rule.object_pattern,
                            object_types=tuple(ObjectType(value) for value in rule.object_types),
                        )
                        for rule in request.rules
                    ),
                    created_by=context.actor_id,
                    created_at=now,
                )
                updated = source.with_scope(scope, now=now)
            except ValueError as error:
                raise ConfigurationError(str(error), details={"field": "scope"}) from None
            configuration = unit.get_configuration(
                context.tenant_id,
                source.id,
                source.current_configuration_version,
            )
            if not isinstance(configuration, SourceConfiguration):
                raise InternalLayer1Error("Source registry is incomplete")
            unit.add_scope(updated, scope)
            return SourceScopeUpdate(updated, configuration, scope)


class LoadPinnedDiscoveryScope:
    """Load the exact immutable scope version selected by an operation run."""

    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self, source_id: UUID, scope_version: int, context: AccessContext
    ) -> DiscoveryScope:
        with self._repository.transaction() as unit:
            source = unit.get_source(context.tenant_id, source_id)
            if source is None or source.source_type is not SourceType.POSTGRESQL:
                raise ResourceNotFoundError("Source not found")
            scope = unit.get_scope(context.tenant_id, source_id, scope_version)
            if not isinstance(scope, DiscoveryScope):
                raise ConfigurationError(
                    "Pinned discovery scope is unavailable",
                    details={"field": "scope_version"},
                )
            return scope
