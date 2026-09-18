"""Immutable source configuration updates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast, overload
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    ConflictError,
    InternalLayer1Error,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.sources import DiscoveryScopeInput, SourceConfigurationInput
from data_platform.layer1.contracts.v2.sources import (
    DiscoveryScopeUpdate as DiscoveryScopeUpdateV2,
)
from data_platform.layer1.contracts.v2.sources import (
    FileScope as FileScopeContract,
)
from data_platform.layer1.contracts.v2.sources import (
    PdfCollectionConfiguration,
    PostgresqlConfiguration,
    RelationalScope,
)
from data_platform.layer1.contracts.v2.sources import (
    SourceConfigurationUpdate as SourceConfigurationUpdateV2,
)
from data_platform.layer1.contracts.v3.sources import (
    ApiOperationScope as ApiOperationScopeV3,
)
from data_platform.layer1.contracts.v3.sources import (
    DiscoveryScopeInput as DiscoveryScopeInputV3,
)
from data_platform.layer1.contracts.v3.sources import (
    McpCapabilityScope as McpCapabilityScopeV3,
)
from data_platform.layer1.contracts.v3.sources import (
    McpHttpConfiguration as McpHttpConfigurationV3,
)
from data_platform.layer1.contracts.v3.sources import (
    McpStdioConfiguration as McpStdioConfigurationV3,
)
from data_platform.layer1.contracts.v3.sources import (
    OpenApiConfiguration as OpenApiConfigurationV3,
)
from data_platform.layer1.contracts.v3.sources import (
    SourceConfigurationInput as SourceConfigurationInputV3,
)
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityKind,
    CapabilityScopeRule,
    DiscoveryScope,
    DiscoveryScopeLike,
    FileDiscoveryScope,
    ObjectType,
    ScopeEffect,
    ScopeKind,
    ScopeRule,
)
from data_platform.layer1.domain.source import (
    AddressingStyle,
    ConfigurationKind,
    FileCollectionConfiguration,
    McpSourceConfiguration,
    OpenApiSourceConfiguration,
    ProtocolSourceConfiguration,
    RegisteredSource,
    SourceConfiguration,
    SourceConfigurationLike,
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
class SourceConfigurationUpdateV2Result:
    source: RegisteredSource
    configuration: SourceConfigurationLike
    scope: DiscoveryScopeLike


@dataclass(frozen=True, slots=True)
class SourceScopeUpdate:
    source: RegisteredSource
    configuration: SourceConfiguration
    scope: DiscoveryScope


@dataclass(frozen=True, slots=True)
class SourceScopeUpdateV2Result:
    source: RegisteredSource
    configuration: SourceConfigurationLike
    scope: DiscoveryScopeLike


class UpdateSourceConfiguration:
    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    @overload
    def execute(
        self,
        source_id: UUID,
        request: SourceConfigurationInput,
        context: AccessContext,
    ) -> SourceConfigurationUpdate: ...

    @overload
    def execute(
        self,
        source_id: UUID,
        request: SourceConfigurationUpdateV2,
        context: AccessContext,
    ) -> SourceConfigurationUpdateV2Result: ...

    @overload
    def execute(
        self,
        source_id: UUID,
        request: SourceConfigurationInputV3,
        context: AccessContext,
    ) -> SourceConfigurationUpdateV2Result: ...

    def execute(
        self,
        source_id: UUID,
        request: SourceConfigurationInput
        | SourceConfigurationUpdateV2
        | SourceConfigurationInputV3,
        context: AccessContext,
    ) -> SourceConfigurationUpdate | SourceConfigurationUpdateV2Result:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            source = unit.lock_source(context.tenant_id, source_id)
            if source is None:
                raise ResourceNotFoundError("Source not found")
            configuration_input = (
                request.configuration
                if isinstance(request, SourceConfigurationUpdateV2)
                else request
            )
            try:
                if source.source_type is SourceType.PDF_COLLECTION and isinstance(
                    configuration_input, PdfCollectionConfiguration
                ):
                    configuration: SourceConfigurationLike = FileCollectionConfiguration.create(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_configuration_version + 1,
                        endpoint_origin=configuration_input.endpoint_origin,
                        bucket=configuration_input.bucket,
                        root_prefix=configuration_input.root_prefix,
                        region=configuration_input.region,
                        addressing_style=AddressingStyle(configuration_input.addressing_style),
                        credential_ref=configuration_input.credential_ref,
                        created_by=context.actor_id,
                        created_at=now,
                    )
                elif source.source_type is SourceType.POSTGRESQL and isinstance(
                    configuration_input,
                    (SourceConfigurationInput, PostgresqlConfiguration),
                ):
                    configuration = SourceConfiguration.create(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_configuration_version + 1,
                        host=configuration_input.host,
                        port=configuration_input.port,
                        database_name=configuration_input.database_name,
                        credential_ref=configuration_input.credential_ref,
                        ssl_mode=SslMode(configuration_input.ssl_mode),
                        created_by=context.actor_id,
                        created_at=now,
                    )
                elif source.source_type is SourceType.REST_API and isinstance(
                    configuration_input, OpenApiConfigurationV3
                ):
                    configuration = OpenApiSourceConfiguration(
                        profile=configuration_input.profile,
                        document_reference_kind=(
                            configuration_input.document_reference.reference_kind
                        ),
                        document_reference=configuration_input.document_reference.reference,
                        service_base_url_override=configuration_input.service_base_url_override,
                        credential_ref=configuration_input.credential_ref,
                        allowed_origins=(
                            configuration_input.external_reference_policy.allowed_origins
                        ),
                        allow_relative=bool(
                            configuration_input.external_reference_policy.allow_relative
                        ),
                        max_document_bytes=configuration_input.budgets.max_document_bytes,
                        max_total_bytes=configuration_input.budgets.max_total_bytes,
                        max_documents=configuration_input.budgets.max_documents,
                        max_reference_depth=configuration_input.budgets.max_reference_depth,
                    ).to_protocol(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_configuration_version + 1,
                        created_by=context.actor_id,
                        created_at=now,
                    )
                elif source.source_type is SourceType.MCP and isinstance(
                    configuration_input, (McpHttpConfigurationV3, McpStdioConfigurationV3)
                ):
                    configuration = McpSourceConfiguration(
                        configuration_kind=ConfigurationKind(
                            configuration_input.configuration_kind
                        ),
                        profile=configuration_input.protocol_profile,
                        endpoint=getattr(configuration_input, "endpoint", None),
                        server_definition_ref=getattr(
                            configuration_input, "server_definition_ref", None
                        ),
                        credential_ref=configuration_input.credential_ref,
                        max_pages=configuration_input.limits.max_pages,
                        max_items=configuration_input.limits.max_items,
                        max_response_bytes=configuration_input.limits.max_response_bytes,
                        policy_version=configuration_input.policy_version,
                    ).to_protocol(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_configuration_version + 1,
                        created_by=context.actor_id,
                        created_at=now,
                    )
                else:
                    raise ValueError("configuration kind does not match source type")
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
            if scope is None or (
                isinstance(configuration, FileCollectionConfiguration)
                != isinstance(scope, FileDiscoveryScope)
            ):
                raise InternalLayer1Error("Source registry is incomplete")
            if isinstance(configuration, ProtocolSourceConfiguration) != isinstance(
                scope, CapabilityDiscoveryScope
            ):
                raise InternalLayer1Error("Source registry is incomplete")
            unit.add_configuration(updated, configuration)
            if isinstance(request, SourceConfigurationUpdateV2) or isinstance(
                configuration_input,
                (OpenApiConfigurationV3, McpHttpConfigurationV3, McpStdioConfigurationV3),
            ):
                return SourceConfigurationUpdateV2Result(updated, configuration, scope)
            return SourceConfigurationUpdate(
                updated,
                cast(SourceConfiguration, configuration),
                cast(DiscoveryScope, scope),
            )


class UpdateDiscoveryScope:
    """Create the next immutable scope without invalidating the connection gate."""

    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    @overload
    def execute(
        self,
        source_id: UUID,
        request: DiscoveryScopeInput,
        context: AccessContext,
    ) -> SourceScopeUpdate: ...

    @overload
    def execute(
        self,
        source_id: UUID,
        request: DiscoveryScopeUpdateV2,
        context: AccessContext,
    ) -> SourceScopeUpdateV2Result: ...

    @overload
    def execute(
        self,
        source_id: UUID,
        request: DiscoveryScopeInputV3,
        context: AccessContext,
    ) -> SourceScopeUpdateV2Result: ...

    def execute(
        self,
        source_id: UUID,
        request: DiscoveryScopeInput | DiscoveryScopeUpdateV2 | DiscoveryScopeInputV3,
        context: AccessContext,
    ) -> SourceScopeUpdate | SourceScopeUpdateV2Result:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            source = unit.lock_source(context.tenant_id, source_id)
            if source is None:
                raise ResourceNotFoundError("Source not found")
            scope_input: object = (
                request.scope if isinstance(request, DiscoveryScopeUpdateV2) else request
            )
            try:
                if source.source_type is SourceType.PDF_COLLECTION and isinstance(
                    scope_input, FileScopeContract
                ):
                    scope: DiscoveryScopeLike = FileDiscoveryScope.create(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_scope_version + 1,
                        rules=tuple(rule.to_domain() for rule in scope_input.rules),
                        created_by=context.actor_id,
                        created_at=now,
                    )
                elif source.source_type is SourceType.POSTGRESQL and isinstance(
                    scope_input, (DiscoveryScopeInput, RelationalScope)
                ):
                    scope = DiscoveryScope.create(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_scope_version + 1,
                        rules=tuple(
                            ScopeRule(
                                effect=ScopeEffect(rule.effect),
                                schema_pattern=rule.schema_pattern,
                                object_pattern=rule.object_pattern,
                                object_types=tuple(
                                    ObjectType(value) for value in rule.object_types
                                ),
                            )
                            for rule in scope_input.rules
                        ),
                        created_by=context.actor_id,
                        created_at=now,
                    )
                elif source.source_type is SourceType.REST_API and isinstance(
                    scope_input, ApiOperationScopeV3
                ):
                    scope = CapabilityDiscoveryScope.create(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_scope_version + 1,
                        scope_kind=ScopeKind.API_OPERATION,
                        rules=tuple(
                            CapabilityScopeRule(
                                effect=ScopeEffect(rule.effect),
                                path_pattern=rule.path_pattern,
                                methods=tuple(rule.methods),
                                tags=rule.tags,
                            )
                            for rule in scope_input.rules
                        ),
                        created_by=context.actor_id,
                        created_at=now,
                    )
                elif source.source_type is SourceType.MCP and isinstance(
                    scope_input, McpCapabilityScopeV3
                ):
                    scope = CapabilityDiscoveryScope.create(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        version_number=source.current_scope_version + 1,
                        scope_kind=ScopeKind.MCP_CAPABILITY,
                        rules=tuple(
                            CapabilityScopeRule(
                                effect=ScopeEffect(rule.effect),
                                capability_kinds=tuple(
                                    CapabilityKind(item) for item in rule.capability_kinds
                                ),
                                identity_pattern=rule.identity_pattern,
                            )
                            for rule in scope_input.rules
                        ),
                        created_by=context.actor_id,
                        created_at=now,
                    )
                else:
                    raise ValueError("scope kind does not match source type")
                updated = source.with_scope(scope, now=now)
            except ValueError as error:
                raise ConfigurationError(str(error), details={"field": "scope"}) from None
            configuration = unit.get_configuration(
                context.tenant_id,
                source.id,
                source.current_configuration_version,
            )
            if configuration is None or (
                isinstance(scope, FileDiscoveryScope)
                != isinstance(configuration, FileCollectionConfiguration)
            ):
                raise InternalLayer1Error("Source registry is incomplete")
            if isinstance(scope, CapabilityDiscoveryScope) != isinstance(
                configuration, ProtocolSourceConfiguration
            ):
                raise InternalLayer1Error("Source registry is incomplete")
            unit.add_scope(updated, scope)
            if isinstance(request, DiscoveryScopeUpdateV2) or isinstance(
                scope_input, (ApiOperationScopeV3, McpCapabilityScopeV3)
            ):
                return SourceScopeUpdateV2Result(updated, configuration, scope)
            return SourceScopeUpdate(
                updated,
                cast(SourceConfiguration, configuration),
                cast(DiscoveryScope, scope),
            )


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
