"""Static configuration and publication policies."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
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
from data_platform.layer1_integration.m01_source_registry.domain.enums import SourceType
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.scopes import (
    GoogleDriveScope,
    McpServerScope,
    MongoDBScope,
    PostgreSQLScope,
    RestOpenApiScope,
    S3Scope,
)

_SHAPES: dict[SourceType, tuple[type[object], type[object]]] = {
    SourceType.POSTGRESQL: (PostgreSQLEndpoint, PostgreSQLScope),
    SourceType.MONGODB: (MongoDBEndpoint, MongoDBScope),
    SourceType.S3_COMPATIBLE: (S3Endpoint, S3Scope),
    SourceType.GOOGLE_DRIVE: (GoogleDriveEndpoint, GoogleDriveScope),
    SourceType.REST_OPENAPI: (RestOpenApiEndpoint, RestOpenApiScope),
    SourceType.MCP_SERVER: (McpServerEndpoint, McpServerScope),
}
_SENSITIVE_KEYS = frozenset(
    {"password", "secret", "token", "authorization", "private_key", "access_key", "api_key"}
)

_BASELINE_ADAPTER_MAJOR: dict[SourceType, int] = dict.fromkeys(SourceType, 1)


def baseline_adapter_major(source_type: SourceType) -> int:
    """Return the reviewed major used only when creating a new DRAFT."""
    return _BASELINE_ADAPTER_MAJOR[source_type]


def _contains_secret(value: object, key: str = "") -> bool:
    if any(term in key.lower() for term in _SENSITIVE_KEYS):
        return value not in {None, "", "[REDACTED]"}
    if isinstance(value, dict):
        return any(_contains_secret(item, str(item_key)) for item_key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_secret(item) for item in value)
    if isinstance(value, str) and "://" in value:
        authority = value.split("://", 1)[1].split("/", 1)[0]
        return "@" in authority
    return False


def validate_configuration(configuration: SourceConfiguration) -> None:
    endpoint_type, scope_type = _SHAPES[configuration.source_type]
    if not isinstance(configuration.endpoint, endpoint_type) or not isinstance(
        configuration.scope, scope_type
    ):
        raise SourceRegistryError(
            "L1-INVALID-CONFIG-SHAPE",
            "endpoint and scope must match source type",
            status=422,
        )
    if _contains_secret(asdict(configuration.endpoint)) or _contains_secret(
        asdict(configuration.scope)
    ):
        raise SourceRegistryError(
            "L1-SECRET-IN-CONFIG",
            "credential material is forbidden in source configuration",
            status=422,
            field_path="endpoint",
        )
    if (
        isinstance(configuration.endpoint, S3Endpoint)
        and isinstance(configuration.scope, S3Scope)
        and configuration.endpoint.bucket != configuration.scope.bucket
    ):
        raise SourceRegistryError(
            "L1-INVALID-CONFIG-SHAPE", "S3 endpoint and scope buckets must match", status=422
        )
    if (
        isinstance(configuration.endpoint, MongoDBEndpoint)
        and isinstance(configuration.scope, MongoDBScope)
        and configuration.endpoint.database != configuration.scope.database
    ):
        raise SourceRegistryError(
            "L1-INVALID-CONFIG-SHAPE",
            "MongoDB endpoint and scope databases must match",
            status=422,
        )


@dataclass(frozen=True, slots=True)
class PublishFacts:
    validation_succeeded: bool
    discovery_succeeded: bool
    adapter_enabled: bool
    fact_config_version_id: str
    target_config_version_id: str
    candidate_observed_at: datetime
    now: datetime


def failed_publish_gates(facts: PublishFacts) -> tuple[str, ...]:
    failures: list[str] = []
    if not facts.validation_succeeded:
        failures.append("VALIDATION_NOT_SUCCEEDED")
    if not facts.discovery_succeeded:
        failures.append("DISCOVERY_NOT_SUCCEEDED")
    if not facts.adapter_enabled:
        failures.append("ADAPTER_DISABLED")
    if facts.fact_config_version_id != facts.target_config_version_id:
        failures.append("FACT_VERSION_MISMATCH")
    if facts.now - facts.candidate_observed_at > timedelta(seconds=900):
        failures.append("MANIFEST_CANDIDATE_STALE")
    return tuple(failures)
