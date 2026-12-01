"""Explicit mapping between M01 rows and framework-free domain objects."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
    AdapterPin,
    CredentialBinding,
    SourceConfiguration,
)
from data_platform.layer1_integration.m01_source_registry.domain.endpoints import (
    GoogleDriveEndpoint,
    McpServerEndpoint,
    MongoDBEndpoint,
    PostgreSQLEndpoint,
    RestOpenApiEndpoint,
    S3Endpoint,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    ConfigLifecycle,
    CredentialType,
    SourceLifecycle,
    SourceType,
    TlsMode,
)
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OrganizationId,
    OwnerId,
    SourceId,
    SourceKey,
)
from data_platform.layer1_integration.m01_source_registry.domain.scopes import (
    GoogleDriveScope,
    McpServerScope,
    MongoDBScope,
    PostgreSQLScope,
    RestOpenApiScope,
    S3Scope,
)
from data_platform.layer1_integration.m01_source_registry.domain.source import (
    LogicalSource,
    SourceConfigVersion,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    ConfigVersionRow,
    SourceRow,
)


def _endpoint(source_type: SourceType, value: dict[str, Any]) -> object:
    if "tls_mode" in value:
        value = {**value, "tls_mode": TlsMode(value["tls_mode"])}
    mapping = {
        SourceType.POSTGRESQL: PostgreSQLEndpoint,
        SourceType.MONGODB: MongoDBEndpoint,
        SourceType.S3_COMPATIBLE: S3Endpoint,
        SourceType.GOOGLE_DRIVE: GoogleDriveEndpoint,
        SourceType.REST_OPENAPI: RestOpenApiEndpoint,
        SourceType.MCP_SERVER: McpServerEndpoint,
    }
    if "hosts" in value:
        value = {**value, "hosts": tuple(value["hosts"])}
    return mapping[source_type](**value)


def _scope(source_type: SourceType, value: dict[str, Any]) -> object:
    for key, item in tuple(value.items()):
        if isinstance(item, list):
            value[key] = tuple(item)
    mapping = {
        SourceType.POSTGRESQL: PostgreSQLScope,
        SourceType.MONGODB: MongoDBScope,
        SourceType.S3_COMPATIBLE: S3Scope,
        SourceType.GOOGLE_DRIVE: GoogleDriveScope,
        SourceType.REST_OPENAPI: RestOpenApiScope,
        SourceType.MCP_SERVER: McpServerScope,
    }
    return mapping[source_type](**value)


def config_to_row(config: SourceConfigVersion) -> ConfigVersionRow:
    pin = asdict(config.configuration.adapter_pin) if config.configuration.adapter_pin else None
    return ConfigVersionRow(
        config_version_id=config.config_version_id,
        source_id=config.source_id.value,
        organization_id=config.organization_id.value,
        version_no=config.version_no,
        status=config.status.value,
        source_type=config.configuration.source_type.value,
        endpoint=asdict(config.configuration.endpoint),
        scope=asdict(config.configuration.scope),
        credential_ref_id=config.configuration.credential.reference_id,
        credential_type=config.configuration.credential.credential_type.value,
        credential_revision=config.configuration.credential.revision,
        tls_profile_ref=config.configuration.tls_profile_ref,
        adapter_pin=pin,
        discovery_policy=dict(config.configuration.discovery_policy),
        canonical_hash=config.canonical_hash,
        change_summary=config.change_summary,
        created_by=config.created_by,
        created_at=config.created_at,
        validated_at=config.validated_at,
        published_at=config.published_at,
        superseded_at=config.superseded_at,
        rejected_at=config.rejected_at,
        validation_fact_id=config.validation_fact_id,
        discovery_fact_id=config.discovery_fact_id,
    )


def config_from_row(row: ConfigVersionRow) -> SourceConfigVersion:
    source_type = SourceType(row.source_type)
    pin = AdapterPin(**row.adapter_pin) if row.adapter_pin else None
    configuration = SourceConfiguration(
        source_type=source_type,
        endpoint=_endpoint(source_type, dict(row.endpoint)),  # type: ignore[arg-type]
        scope=_scope(source_type, dict(row.scope)),  # type: ignore[arg-type]
        credential=CredentialBinding(
            row.credential_ref_id,
            CredentialType(row.credential_type),
            row.credential_revision,
        ),
        tls_profile_ref=row.tls_profile_ref,
        adapter_pin=pin,
        discovery_policy=dict(row.discovery_policy),
    )
    return SourceConfigVersion(
        config_version_id=row.config_version_id,
        source_id=SourceId(row.source_id),
        organization_id=OrganizationId(row.organization_id),
        version_no=row.version_no,
        status=ConfigLifecycle(row.status),
        configuration=configuration,
        canonical_hash=row.canonical_hash,
        change_summary=row.change_summary,
        created_by=row.created_by,
        created_at=row.created_at,
        validated_at=row.validated_at,
        published_at=row.published_at,
        superseded_at=row.superseded_at,
        rejected_at=row.rejected_at,
        validation_fact_id=row.validation_fact_id,
        discovery_fact_id=row.discovery_fact_id,
    )


def source_to_row(source: LogicalSource) -> SourceRow:
    return SourceRow(
        source_id=source.source_id.value,
        organization_id=source.organization_id.value,
        source_key=source.source_key.value,
        display_name=source.display_name.value,
        source_type=source.source_type.value,
        source_kind=source.source_kind.value,
        technical_owner_id=source.technical_owner_id.value,
        business_owner_id=source.business_owner_id.value if source.business_owner_id else None,
        lifecycle=source.lifecycle.value,
        published_config_version_id=source.published_config_version_id,
        row_version=source.row_version,
        created_at=source.created_at,
        updated_at=source.updated_at,
        disabled_at=source.disabled_at,
        archived_at=source.archived_at,
    )


def source_from_rows(row: SourceRow, configs: list[ConfigVersionRow]) -> LogicalSource:
    return LogicalSource(
        source_id=SourceId(row.source_id),
        organization_id=OrganizationId(row.organization_id),
        source_key=SourceKey.parse(row.source_key),
        display_name=DisplayName.parse(row.display_name),
        source_type=SourceType(row.source_type),
        technical_owner_id=OwnerId(row.technical_owner_id),
        business_owner_id=OwnerId(row.business_owner_id) if row.business_owner_id else None,
        lifecycle=SourceLifecycle(row.lifecycle),
        row_version=row.row_version,
        created_at=row.created_at,
        updated_at=row.updated_at,
        published_config_version_id=row.published_config_version_id,
        disabled_at=row.disabled_at,
        archived_at=row.archived_at,
        versions={item.version_no: config_from_row(item) for item in configs},
    )
