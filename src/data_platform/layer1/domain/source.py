"""Source registry identities and lifecycle rules."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

from data_platform.layer1.domain.scope import DiscoveryScopeLike


class SourceType(StrEnum):
    POSTGRESQL = "POSTGRESQL"
    PDF_COLLECTION = "PDF_COLLECTION"
    REST_API = "REST_API"
    MCP = "MCP"


class ConfigurationKind(StrEnum):
    POSTGRESQL = "POSTGRESQL"
    S3_COMPATIBLE_PDF = "S3_COMPATIBLE_PDF"
    OPENAPI = "OPENAPI"
    MCP_STREAMABLE_HTTP = "MCP_STREAMABLE_HTTP"
    MCP_TRUSTED_STDIO = "MCP_TRUSTED_STDIO"


class AddressingStyle(StrEnum):
    PATH = "path"


class SourceLifecycle(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"


class SourceHealth(StrEnum):
    UNKNOWN = "UNKNOWN"
    HEALTHY = "HEALTHY"
    UNHEALTHY = "UNHEALTHY"


class SslMode(StrEnum):
    DISABLE = "disable"
    PREFER = "prefer"
    REQUIRE = "require"


def _aware(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value


def normalize_source_name(value: str) -> tuple[str, str]:
    display_name = unicodedata.normalize("NFKC", value).strip()
    if not 1 <= len(display_name) <= 128:
        raise ValueError("source name must contain 1-128 characters")
    return display_name, display_name.casefold()


def normalize_host(value: str) -> str:
    normalized = value.strip().lower().rstrip(".")
    if not 1 <= len(normalized) <= 253 or any(character.isspace() for character in normalized):
        raise ValueError("host is invalid")
    return normalized


def logical_endpoint_fingerprint(host: str, port: int, database_name: str) -> str:
    normalized_host = normalize_host(host)
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    if not 1 <= len(database_name) <= 63:
        raise ValueError("database_name must contain 1-63 characters")
    canonical = json.dumps(
        [SourceType.POSTGRESQL.value, normalized_host, port, database_name],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def normalize_endpoint_origin(value: str) -> str:
    raw = value.strip()
    try:
        parsed = urlsplit(raw)
        port = parsed.port
    except ValueError:
        raise ValueError("endpoint_origin is invalid") from None
    if (
        parsed.scheme not in {"http", "https"}
        or parsed.hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise ValueError("endpoint_origin must be an HTTP(S) origin without credentials")
    hostname = parsed.hostname.lower().rstrip(".")
    if not hostname or any(character.isspace() for character in hostname):
        raise ValueError("endpoint_origin host is invalid")
    default_port = (parsed.scheme == "http" and port in {None, 80}) or (
        parsed.scheme == "https" and port in {None, 443}
    )
    rendered_host = f"[{hostname}]" if ":" in hostname else hostname
    netloc = rendered_host if default_port else f"{rendered_host}:{port}"
    return urlunsplit((parsed.scheme, netloc, "", "", ""))


def normalize_bucket(value: str) -> str:
    bucket = value.strip()
    if not 1 <= len(bucket) <= 255 or any(character.isspace() for character in bucket):
        raise ValueError("bucket is invalid")
    return bucket


def normalize_root_prefix(value: str) -> str:
    if "\x00" in value or value.startswith("/") or "//" in value:
        raise ValueError("root_prefix must be a canonical relative object prefix")
    if len(value.encode("utf-8")) > 1024:
        raise ValueError("root_prefix must not exceed 1024 UTF-8 bytes")
    unmarked = value[:-1] if value.endswith("/") else value
    if any(segment in {".", ".."} for segment in unmarked.split("/")):
        raise ValueError("root_prefix must not contain traversal segments")
    return f"{unmarked}/" if unmarked else ""


def file_collection_endpoint_fingerprint(
    endpoint_origin: str,
    bucket: str,
    root_prefix: str,
) -> str:
    canonical = json.dumps(
        [
            SourceType.PDF_COLLECTION.value,
            "S3_COMPATIBLE",
            normalize_endpoint_origin(endpoint_origin),
            normalize_bucket(bucket),
            normalize_root_prefix(root_prefix),
        ],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def capability_endpoint_fingerprint(
    source_type: SourceType,
    configuration_kind: ConfigurationKind,
    logical_reference: str,
    profile: str,
) -> str:
    """Hash a non-secret REST/MCP location without changing legacy algorithms."""
    if source_type not in {SourceType.REST_API, SourceType.MCP}:
        raise ValueError("capability endpoint requires REST_API or MCP source type")
    if (
        configuration_kind
        not in {
            ConfigurationKind.OPENAPI,
            ConfigurationKind.MCP_STREAMABLE_HTTP,
            ConfigurationKind.MCP_TRUSTED_STDIO,
        }
        or not logical_reference.strip()
        or not profile.strip()
    ):
        raise ValueError("capability endpoint input is invalid")
    canonical = json.dumps(
        [
            source_type.value,
            configuration_kind.value,
            logical_reference.strip(),
            profile.strip(),
        ],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True, slots=True)
class SourceConfiguration:
    id: UUID
    tenant_id: str
    source_id: UUID
    version_number: int
    host: str
    port: int
    database_name: str
    credential_ref: str
    ssl_mode: SslMode
    endpoint_fingerprint: str
    created_by: str
    created_at: datetime

    @property
    def configuration_kind(self) -> ConfigurationKind:
        return ConfigurationKind.POSTGRESQL

    @classmethod
    def create(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        host: str,
        port: int,
        database_name: str,
        credential_ref: str,
        ssl_mode: SslMode,
        created_by: str,
        created_at: datetime,
        configuration_id: UUID | None = None,
    ) -> SourceConfiguration:
        normalized_host = normalize_host(host)
        if version_number < 1:
            raise ValueError("configuration version must be positive")
        if not 1 <= len(credential_ref.strip()) <= 256:
            raise ValueError("credential_ref must contain 1-256 characters")
        _aware(created_at, "created_at")
        fingerprint = logical_endpoint_fingerprint(normalized_host, port, database_name)
        return cls(
            id=configuration_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            host=normalized_host,
            port=port,
            database_name=database_name,
            credential_ref=credential_ref.strip(),
            ssl_mode=ssl_mode,
            endpoint_fingerprint=fingerprint,
            created_by=created_by,
            created_at=created_at,
        )


@dataclass(frozen=True, slots=True)
class FileCollectionConfiguration:
    id: UUID
    tenant_id: str
    source_id: UUID
    version_number: int
    endpoint_origin: str
    bucket: str
    root_prefix: str
    region: str | None
    addressing_style: AddressingStyle
    credential_ref: str
    endpoint_fingerprint: str
    created_by: str
    created_at: datetime

    @property
    def configuration_kind(self) -> ConfigurationKind:
        return ConfigurationKind.S3_COMPATIBLE_PDF

    @classmethod
    def create(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        endpoint_origin: str,
        bucket: str,
        root_prefix: str,
        credential_ref: str,
        created_by: str,
        created_at: datetime,
        region: str | None = None,
        addressing_style: AddressingStyle = AddressingStyle.PATH,
        configuration_id: UUID | None = None,
    ) -> FileCollectionConfiguration:
        if version_number < 1:
            raise ValueError("configuration version must be positive")
        normalized_reference = credential_ref.strip()
        if (
            not 1 <= len(normalized_reference) <= 256
            or "://" not in normalized_reference
            or any(character in normalized_reference for character in ("\x00", "\r", "\n"))
        ):
            raise ValueError("credential_ref must be an opaque reference")
        normalized_region = region.strip() if region is not None else None
        if normalized_region == "" or (
            normalized_region is not None and len(normalized_region) > 64
        ):
            raise ValueError("region is invalid")
        normalized_origin = normalize_endpoint_origin(endpoint_origin)
        normalized_bucket = normalize_bucket(bucket)
        normalized_root = normalize_root_prefix(root_prefix)
        _aware(created_at, "created_at")
        return cls(
            id=configuration_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            endpoint_origin=normalized_origin,
            bucket=normalized_bucket,
            root_prefix=normalized_root,
            region=normalized_region,
            addressing_style=addressing_style,
            credential_ref=normalized_reference,
            endpoint_fingerprint=file_collection_endpoint_fingerprint(
                normalized_origin, normalized_bucket, normalized_root
            ),
            created_by=created_by,
            created_at=created_at,
        )


@dataclass(frozen=True, slots=True)
class ProtocolSourceConfiguration:
    """Closed persistence envelope refined by REST/MCP story-specific configurations."""

    id: UUID
    tenant_id: str
    source_id: UUID
    version_number: int
    configuration_kind: ConfigurationKind
    profile: str
    logical_reference: str
    payload: dict[str, object]
    credential_ref: str | None
    endpoint_fingerprint: str
    created_by: str
    created_at: datetime

    def __post_init__(self) -> None:
        if self.configuration_kind not in {
            ConfigurationKind.OPENAPI,
            ConfigurationKind.MCP_STREAMABLE_HTTP,
            ConfigurationKind.MCP_TRUSTED_STDIO,
        }:
            raise ValueError("protocol configuration kind is invalid")
        if self.version_number < 1 or not self.profile or not self.logical_reference:
            raise ValueError("protocol configuration is incomplete")
        if self.credential_ref is not None and not 1 <= len(self.credential_ref) <= 256:
            raise ValueError("credential_ref must contain 1-256 characters")
        if len(self.endpoint_fingerprint) != 64:
            raise ValueError("endpoint fingerprint must be SHA-256")
        _aware(self.created_at, "created_at")

    @classmethod
    def create(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        source_type: SourceType,
        configuration_kind: ConfigurationKind,
        profile: str,
        logical_reference: str,
        payload: dict[str, object],
        credential_ref: str | None,
        created_by: str,
        created_at: datetime,
        configuration_id: UUID | None = None,
    ) -> ProtocolSourceConfiguration:
        return cls(
            id=configuration_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            configuration_kind=configuration_kind,
            profile=profile.strip(),
            logical_reference=logical_reference.strip(),
            payload=dict(payload),
            credential_ref=credential_ref.strip() if credential_ref is not None else None,
            endpoint_fingerprint=capability_endpoint_fingerprint(
                source_type,
                configuration_kind,
                logical_reference,
                profile,
            ),
            created_by=created_by,
            created_at=created_at,
        )


@dataclass(frozen=True, slots=True)
class OpenApiSourceConfiguration:
    """Typed OpenAPI configuration persisted as a ProtocolSourceConfiguration envelope."""

    profile: str
    document_reference_kind: str
    document_reference: str
    service_base_url_override: str | None
    credential_ref: str | None
    allowed_origins: tuple[str, ...]
    allow_relative: bool
    max_document_bytes: int
    max_total_bytes: int
    max_documents: int
    max_reference_depth: int

    def __post_init__(self) -> None:
        if self.profile != "3.1.1":
            raise ValueError("OpenAPI profile must be 3.1.1")
        if self.document_reference_kind not in {"MANAGED_OBJECT", "HTTPS"}:
            raise ValueError("OpenAPI document reference kind is invalid")
        if self.document_reference_kind == "HTTPS" and not self.document_reference.startswith(
            "https://"
        ):
            raise ValueError("HTTPS OpenAPI documents must use https://")
        if not self.document_reference:
            raise ValueError("OpenAPI document reference is required")

    @classmethod
    def from_protocol(
        cls, configuration: ProtocolSourceConfiguration
    ) -> OpenApiSourceConfiguration:
        if configuration.configuration_kind is not ConfigurationKind.OPENAPI:
            raise ValueError("configuration is not OpenAPI")
        payload = configuration.payload
        reference = payload.get("document_reference")
        if not isinstance(reference, dict):
            raise ValueError("OpenAPI document_reference is required")
        policy = payload.get("external_reference_policy")
        budgets = payload.get("budgets")
        if not isinstance(policy, dict) or not isinstance(budgets, dict):
            raise ValueError("OpenAPI policy and budgets are required")
        origins = policy.get("allowed_origins") or ()
        return cls(
            profile=configuration.profile,
            document_reference_kind=str(reference.get("reference_kind")),
            document_reference=str(reference.get("reference")),
            service_base_url_override=(
                str(payload["service_base_url_override"])
                if payload.get("service_base_url_override") is not None
                else None
            ),
            credential_ref=configuration.credential_ref,
            allowed_origins=tuple(str(item) for item in origins),
            allow_relative=bool(policy.get("allow_relative", True)),
            max_document_bytes=int(budgets["max_document_bytes"]),
            max_total_bytes=int(budgets["max_total_bytes"]),
            max_documents=int(budgets["max_documents"]),
            max_reference_depth=int(budgets["max_reference_depth"]),
        )

    def to_protocol(
        self,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        created_by: str,
        created_at: datetime,
        configuration_id: UUID | None = None,
    ) -> ProtocolSourceConfiguration:
        return ProtocolSourceConfiguration.create(
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            source_type=SourceType.REST_API,
            configuration_kind=ConfigurationKind.OPENAPI,
            profile=self.profile,
            logical_reference=self.document_reference,
            payload={
                "document_reference": {
                    "reference_kind": self.document_reference_kind,
                    "reference": self.document_reference,
                },
                "service_base_url_override": self.service_base_url_override,
                "external_reference_policy": {
                    "allow_relative": self.allow_relative,
                    "allowed_origins": list(self.allowed_origins),
                },
                "budgets": {
                    "max_document_bytes": self.max_document_bytes,
                    "max_total_bytes": self.max_total_bytes,
                    "max_documents": self.max_documents,
                    "max_reference_depth": self.max_reference_depth,
                },
            },
            credential_ref=self.credential_ref,
            created_by=created_by,
            created_at=created_at,
            configuration_id=configuration_id,
        )


def _reject_shell_reference(value: str) -> str:
    reference = value.strip()
    if (
        not reference
        or any(character.isspace() for character in reference)
        or any(character in reference for character in "|&;`$")
    ):
        raise ValueError("server_definition_ref must be an opaque reference")
    return reference


@dataclass(frozen=True, slots=True)
class McpSourceConfiguration:
    """Typed MCP configuration persisted as a ProtocolSourceConfiguration envelope."""

    configuration_kind: ConfigurationKind
    profile: str
    endpoint: str | None
    server_definition_ref: str | None
    credential_ref: str | None
    max_pages: int
    max_items: int
    max_response_bytes: int
    policy_version: str

    def __post_init__(self) -> None:
        if self.profile != "2025-11-25":
            raise ValueError("MCP protocol profile must be 2025-11-25")
        if self.configuration_kind is ConfigurationKind.MCP_STREAMABLE_HTTP:
            if self.endpoint is None or not self.endpoint.startswith("https://"):
                raise ValueError("MCP Streamable HTTP endpoint must use https://")
            if self.server_definition_ref is not None:
                raise ValueError("Streamable HTTP configuration cannot include a server definition")
        elif self.configuration_kind is ConfigurationKind.MCP_TRUSTED_STDIO:
            if self.server_definition_ref is None:
                raise ValueError("trusted stdio configuration requires server_definition_ref")
            _reject_shell_reference(self.server_definition_ref)
            if self.endpoint is not None:
                raise ValueError("trusted stdio configuration cannot include an HTTP endpoint")
        else:
            raise ValueError("MCP configuration kind is invalid")
        if self.max_pages < 1 or self.max_items < 1 or self.max_response_bytes < 1:
            raise ValueError("MCP listing limits must be finite and positive")
        if not self.policy_version.strip():
            raise ValueError("MCP policy_version is required")

    @property
    def logical_reference(self) -> str:
        if self.configuration_kind is ConfigurationKind.MCP_STREAMABLE_HTTP:
            return str(self.endpoint)
        return str(self.server_definition_ref)

    @classmethod
    def from_protocol(cls, configuration: ProtocolSourceConfiguration) -> McpSourceConfiguration:
        if configuration.configuration_kind not in {
            ConfigurationKind.MCP_STREAMABLE_HTTP,
            ConfigurationKind.MCP_TRUSTED_STDIO,
        }:
            raise ValueError("configuration is not MCP")
        payload = configuration.payload
        limits = payload.get("limits")
        if not isinstance(limits, dict):
            raise ValueError("MCP limits are required")
        return cls(
            configuration_kind=configuration.configuration_kind,
            profile=configuration.profile,
            endpoint=str(payload["endpoint"]) if payload.get("endpoint") is not None else None,
            server_definition_ref=(
                str(payload["server_definition_ref"])
                if payload.get("server_definition_ref") is not None
                else None
            ),
            credential_ref=configuration.credential_ref,
            max_pages=int(limits["max_pages"]),
            max_items=int(limits["max_items"]),
            max_response_bytes=int(limits["max_response_bytes"]),
            policy_version=str(payload.get("policy_version") or ""),
        )

    def to_protocol(
        self,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        created_by: str,
        created_at: datetime,
        configuration_id: UUID | None = None,
    ) -> ProtocolSourceConfiguration:
        payload: dict[str, object] = {
            "limits": {
                "max_pages": self.max_pages,
                "max_items": self.max_items,
                "max_response_bytes": self.max_response_bytes,
            },
            "policy_version": self.policy_version,
        }
        if self.configuration_kind is ConfigurationKind.MCP_STREAMABLE_HTTP:
            payload["endpoint"] = self.endpoint
        else:
            payload["server_definition_ref"] = self.server_definition_ref
        return ProtocolSourceConfiguration.create(
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            source_type=SourceType.MCP,
            configuration_kind=self.configuration_kind,
            profile=self.profile,
            logical_reference=self.logical_reference,
            payload=payload,
            credential_ref=self.credential_ref,
            created_by=created_by,
            created_at=created_at,
            configuration_id=configuration_id,
        )


SourceConfigurationLike = (
    SourceConfiguration | FileCollectionConfiguration | ProtocolSourceConfiguration
)


@dataclass(frozen=True, slots=True)
class RegisteredSource:
    id: UUID
    tenant_id: str
    source_type: SourceType
    display_name: str
    normalized_name: str
    description: str | None
    logical_endpoint_fingerprint: str
    lifecycle: SourceLifecycle
    health: SourceHealth
    current_configuration_version: int
    current_scope_version: int
    latest_connection_run_id: UUID | None
    latest_discovery_run_id: UUID | None
    first_created_at: datetime
    updated_at: datetime
    row_version: int

    @classmethod
    def register(
        cls,
        *,
        tenant_id: str,
        name: str,
        endpoint_fingerprint: str,
        created_at: datetime,
        description: str | None = None,
        source_id: UUID | None = None,
        source_type: SourceType = SourceType.POSTGRESQL,
    ) -> RegisteredSource:
        display_name, normalized_name = normalize_source_name(name)
        _aware(created_at, "created_at")
        if description is not None and len(description) > 1024:
            raise ValueError("description must not exceed 1024 characters")
        if len(endpoint_fingerprint) != 64:
            raise ValueError("endpoint fingerprint must be SHA-256")
        return cls(
            id=source_id or uuid4(),
            tenant_id=tenant_id,
            source_type=source_type,
            display_name=display_name,
            normalized_name=normalized_name,
            description=description,
            logical_endpoint_fingerprint=endpoint_fingerprint,
            lifecycle=SourceLifecycle.DRAFT,
            health=SourceHealth.UNKNOWN,
            current_configuration_version=1,
            current_scope_version=1,
            latest_connection_run_id=None,
            latest_discovery_run_id=None,
            first_created_at=created_at,
            updated_at=created_at,
            row_version=1,
        )

    def with_configuration(
        self, configuration: SourceConfigurationLike, *, now: datetime
    ) -> RegisteredSource:
        _aware(now, "updated_at")
        if configuration.tenant_id != self.tenant_id or configuration.source_id != self.id:
            raise ValueError("configuration must belong to source tenant")
        if configuration.version_number != self.current_configuration_version + 1:
            raise ValueError("configuration version must be the next version")
        return replace(
            self,
            logical_endpoint_fingerprint=configuration.endpoint_fingerprint,
            lifecycle=SourceLifecycle.DRAFT,
            health=SourceHealth.UNKNOWN,
            current_configuration_version=configuration.version_number,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def with_scope(self, scope: DiscoveryScopeLike, *, now: datetime) -> RegisteredSource:
        """Advance only the discovery boundary; connection eligibility remains valid."""
        _aware(now, "updated_at")
        if scope.tenant_id != self.tenant_id or scope.source_id != self.id:
            raise ValueError("scope must belong to source tenant")
        if scope.version_number != self.current_scope_version + 1:
            raise ValueError("scope version must be the next version")
        return replace(
            self,
            current_scope_version=scope.version_number,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def with_connection_result(
        self,
        *,
        configuration_version: int,
        run_id: UUID,
        succeeded: bool,
        now: datetime,
    ) -> RegisteredSource:
        _aware(now, "updated_at")
        if configuration_version != self.current_configuration_version:
            return self
        return replace(
            self,
            lifecycle=SourceLifecycle.ACTIVE if succeeded else self.lifecycle,
            health=SourceHealth.HEALTHY if succeeded else SourceHealth.UNHEALTHY,
            latest_connection_run_id=run_id,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def with_discovery_result(self, *, run_id: UUID, now: datetime) -> RegisteredSource:
        """Advance the pointer only after a complete canonical snapshot is published."""
        _aware(now, "updated_at")
        return replace(
            self,
            latest_discovery_run_id=run_id,
            updated_at=now,
            row_version=self.row_version + 1,
        )
