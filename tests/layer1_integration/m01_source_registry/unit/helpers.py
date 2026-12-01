"""Deterministic domain builders for M01 tests."""

from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.models import (
    AccessContext,
    CommandMetadata,
    ConfigurationInput,
)
from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
    AdapterPin,
    CredentialBinding,
    SourceConfiguration,
)
from data_platform.layer1_integration.m01_source_registry.domain.endpoints import PostgreSQLEndpoint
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
from data_platform.layer1_integration.m01_source_registry.domain.scopes import PostgreSQLScope
from data_platform.layer1_integration.m01_source_registry.domain.source import (
    LogicalSource,
    SourceConfigVersion,
)

NOW = datetime(2026, 10, 11, 8, tzinfo=UTC)


def uuid7(number: int) -> UUID:
    return UUID(int=(7 << 76) | (2 << 62) | number)


def postgres_configuration() -> SourceConfiguration:
    return SourceConfiguration(
        SourceType.POSTGRESQL,
        PostgreSQLEndpoint("db.internal", 5432, "crm", TlsMode.VERIFY_FULL),
        PostgreSQLScope(("public",), ("public.*",), ()),
        CredentialBinding(uuid7(3), CredentialType.USERNAME_PASSWORD, "rev-1"),
        adapter_pin=AdapterPin("builtin", "1.0.0", "a" * 64),
    )


def configuration_input() -> ConfigurationInput:
    configuration = postgres_configuration()
    return ConfigurationInput(
        configuration.source_type,
        configuration.endpoint,
        configuration.scope,
        configuration.credential.reference_id,
    )


def metadata(
    *,
    key: str = "command-001",
    roles: frozenset[str] = frozenset({"PLATFORM_ADMIN"}),
    if_match: str | None = None,
) -> CommandMetadata:
    return CommandMetadata(
        AccessContext("acme-data", "admin-platform", roles, uuid7(50), uuid7(51)),
        key,
        NOW,
        if_match,
    )


def source(
    *,
    business_owner: bool = True,
    lifecycle: SourceLifecycle = SourceLifecycle.DRAFT,
) -> LogicalSource:
    source_id = SourceId(uuid7(1))
    config = SourceConfigVersion(
        uuid7(2),
        source_id,
        OrganizationId("acme-data"),
        1,
        ConfigLifecycle.DRAFT,
        postgres_configuration(),
        "a" * 64,
        "Initial registration",
        "admin-platform",
        NOW,
    )
    return LogicalSource(
        source_id,
        OrganizationId("acme-data"),
        SourceKey.parse("crm-primary"),
        DisplayName.parse("CRM Primary"),
        SourceType.POSTGRESQL,
        OwnerId("team-integrations"),
        OwnerId("owner-crm") if business_owner else None,
        lifecycle,
        1,
        NOW,
        NOW,
        versions={1: config},
    )
