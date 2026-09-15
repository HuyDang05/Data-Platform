"""Register one typed source and its initial immutable versions atomically."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import cast, overload
from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import ConfigurationError, ConflictError
from data_platform.layer1.contracts.sources import SourceCreate as PostgresqlSourceCreateV1
from data_platform.layer1.contracts.v2.sources import (
    PdfCollectionSourceCreate,
    PostgresqlSourceCreate,
)
from data_platform.layer1.contracts.v2.sources import (
    SourceCreate as SourceCreateV2,
)
from data_platform.layer1.domain.scope import (
    DiscoveryScope,
    DiscoveryScopeLike,
    FileDiscoveryScope,
    ObjectType,
    ScopeEffect,
    ScopeRule,
)
from data_platform.layer1.domain.source import (
    AddressingStyle,
    FileCollectionConfiguration,
    RegisteredSource,
    SourceConfiguration,
    SourceConfigurationLike,
    SourceType,
    SslMode,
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


@dataclass(frozen=True, slots=True)
class SourceRegistrationV2:
    source: RegisteredSource
    configuration: SourceConfigurationLike
    scope: DiscoveryScopeLike


class RegisterSource:
    """Validate uniqueness and create source, configuration v1 and scope v1 together."""

    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    @overload
    def execute(
        self, request: PostgresqlSourceCreateV1, context: AccessContext
    ) -> SourceRegistration: ...

    @overload
    def execute(
        self, request: SourceCreateV2, context: AccessContext
    ) -> SourceRegistrationV2: ...

    def execute(
        self,
        request: PostgresqlSourceCreateV1 | SourceCreateV2,
        context: AccessContext,
    ) -> SourceRegistration | SourceRegistrationV2:
        now = self._clock.now()
        source_id = uuid4()
        document = request.root if isinstance(request, SourceCreateV2) else request
        try:
            display_name, normalized_name = normalize_source_name(document.name)
        except ValueError as error:
            raise ConfigurationError(str(error), details={"field": "name"}) from None

        try:
            configuration = self._configuration(document, context, source_id, now)
        except ValueError as error:
            raise ConfigurationError(str(error), details={"field": "configuration"}) from None

        source_type = (
            SourceType.PDF_COLLECTION
            if isinstance(document, PdfCollectionSourceCreate)
            else SourceType.POSTGRESQL
        )
        source = RegisteredSource.register(
            tenant_id=context.tenant_id,
            name=display_name,
            description=document.description,
            endpoint_fingerprint=configuration.endpoint_fingerprint,
            created_at=now,
            source_id=source_id,
            source_type=source_type,
        )
        try:
            if isinstance(document, PdfCollectionSourceCreate):
                scope: DiscoveryScopeLike = FileDiscoveryScope.create(
                    tenant_id=context.tenant_id,
                    source_id=source_id,
                    version_number=1,
                    rules=tuple(rule.to_domain() for rule in document.scope.rules),
                    created_by=context.actor_id,
                    created_at=now,
                )
            else:
                scope = DiscoveryScope.create(
                    tenant_id=context.tenant_id,
                    source_id=source_id,
                    version_number=1,
                    rules=tuple(
                        ScopeRule(
                            effect=ScopeEffect(rule.effect),
                            schema_pattern=rule.schema_pattern,
                            object_pattern=rule.object_pattern,
                            object_types=tuple(ObjectType(value) for value in rule.object_types),
                        )
                        for rule in document.scope.rules
                    ),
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
            if (
                unit.find_source_by_endpoint(context.tenant_id, configuration.endpoint_fingerprint)
                is not None
            ):
                raise ConflictError(
                    "A source with this logical endpoint already exists",
                    details={"field": "configuration"},
                )
            unit.add_registration(source, configuration, scope)
        if isinstance(request, SourceCreateV2):
            return SourceRegistrationV2(source, configuration, scope)
        return SourceRegistration(
            source,
            cast(SourceConfiguration, configuration),
            cast(DiscoveryScope, scope),
        )

    def _configuration(
        self,
        request: PostgresqlSourceCreateV1 | PostgresqlSourceCreate | PdfCollectionSourceCreate,
        context: AccessContext,
        source_id: UUID,
        created_at: datetime,
    ) -> SourceConfigurationLike:
        if isinstance(request, PdfCollectionSourceCreate):
            file_configuration = request.configuration
            return FileCollectionConfiguration.create(
                tenant_id=context.tenant_id,
                source_id=source_id,
                version_number=1,
                endpoint_origin=file_configuration.endpoint_origin,
                bucket=file_configuration.bucket,
                root_prefix=file_configuration.root_prefix,
                region=file_configuration.region,
                addressing_style=AddressingStyle(file_configuration.addressing_style),
                credential_ref=file_configuration.credential_ref,
                created_by=context.actor_id,
                created_at=created_at,
            )
        postgresql_configuration = request.configuration
        return SourceConfiguration.create(
            tenant_id=context.tenant_id,
            source_id=source_id,
            version_number=1,
            host=postgresql_configuration.host,
            port=postgresql_configuration.port,
            database_name=postgresql_configuration.database_name,
            credential_ref=postgresql_configuration.credential_ref,
            ssl_mode=SslMode(postgresql_configuration.ssl_mode),
            created_by=context.actor_id,
            created_at=created_at,
        )
