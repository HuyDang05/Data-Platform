"""Register one PostgreSQL source and its initial immutable versions atomically."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import ConfigurationError, ConflictError
from data_platform.layer1.contracts.sources import SourceCreate
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import (
    RegisteredSource,
    SourceConfiguration,
    SslMode,
    logical_endpoint_fingerprint,
    normalize_source_name,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class SourceRegistration:
    """The three records created by one successful registration transaction."""

    source: RegisteredSource
    configuration: SourceConfiguration
    scope: DiscoveryScope


class RegisterSource:
    """Validate uniqueness and create source, configuration v1 and scope v1 together."""

    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def execute(self, request: SourceCreate, context: AccessContext) -> SourceRegistration:
        now = self._clock.now()
        source_id = uuid4()
        try:
            display_name, normalized_name = normalize_source_name(request.name)
        except ValueError as error:
            raise ConfigurationError(str(error), details={"field": "name"}) from None

        configuration_input = request.configuration
        try:
            endpoint_fingerprint = logical_endpoint_fingerprint(
                configuration_input.host,
                configuration_input.port,
                configuration_input.database_name,
            )
            configuration = SourceConfiguration.create(
                tenant_id=context.tenant_id,
                source_id=source_id,
                version_number=1,
                host=configuration_input.host,
                port=configuration_input.port,
                database_name=configuration_input.database_name,
                credential_ref=configuration_input.credential_ref,
                ssl_mode=SslMode(configuration_input.ssl_mode),
                created_by=context.actor_id,
                created_at=now,
            )
        except ValueError as error:
            raise ConfigurationError(str(error), details={"field": "configuration"}) from None

        source = RegisteredSource.register(
            tenant_id=context.tenant_id,
            name=display_name,
            description=request.description,
            endpoint_fingerprint=endpoint_fingerprint,
            created_at=now,
            source_id=source_id,
        )
        try:
            rules = tuple(
                ScopeRule(
                    effect=ScopeEffect(rule.effect),
                    schema_pattern=rule.schema_pattern,
                    object_pattern=rule.object_pattern,
                    object_types=tuple(ObjectType(value) for value in rule.object_types),
                )
                for rule in request.scope.rules
            )
            scope = DiscoveryScope.create(
                tenant_id=context.tenant_id,
                source_id=source_id,
                version_number=1,
                rules=rules,
                created_by=context.actor_id,
                created_at=now,
            )
        except ValueError as error:
            raise ConfigurationError(str(error), details={"field": "scope"}) from None

        with self._repository.transaction() as unit:
            if unit.find_source_by_name(context.tenant_id, normalized_name) is not None:
                raise ConflictError(
                    "A source with this name already exists", details={"field": "name"}
                )
            if unit.find_source_by_endpoint(context.tenant_id, endpoint_fingerprint) is not None:
                raise ConflictError(
                    "A source with this logical endpoint already exists",
                    details={"field": "configuration"},
                )
            unit.add_registration(source, configuration, scope)
        return SourceRegistration(source, configuration, scope)
