"""Framework-free immutable endpoint value objects."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from data_platform.layer1_integration.m01_source_registry.domain.enums import TlsMode
from data_platform.layer1_integration.m01_source_registry.domain.errors import validation_error


def _required(value: str, field: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise validation_error("L1-INVALID-ENDPOINT", f"{field} is required", field)
    return normalized


def _https(value: str, field: str) -> str:
    normalized = _required(value, field)
    parsed = urlsplit(normalized)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise validation_error(
            "L1-INVALID-ENDPOINT", f"{field} must be a credential-free HTTPS URL", field
        )
    return normalized.rstrip("/")


@dataclass(frozen=True, slots=True)
class PostgreSQLEndpoint:
    host: str
    port: int
    database: str
    tls_mode: TlsMode

    def __post_init__(self) -> None:
        object.__setattr__(self, "host", _required(self.host, "endpoint.host"))
        object.__setattr__(self, "database", _required(self.database, "endpoint.database"))
        if not 1 <= self.port <= 65535:
            raise validation_error("L1-INVALID-ENDPOINT", "port must be 1-65535", "endpoint.port")


@dataclass(frozen=True, slots=True)
class MongoDBEndpoint:
    database: str
    tls_mode: TlsMode
    hosts: tuple[str, ...] = ()
    srv_host: str | None = None

    def __post_init__(self) -> None:
        hosts = tuple(_required(item, "endpoint.hosts") for item in self.hosts)
        srv = _required(self.srv_host, "endpoint.srv_host") if self.srv_host else None
        if bool(hosts) == bool(srv):
            raise validation_error(
                "L1-INVALID-ENDPOINT",
                "exactly one of hosts or srv_host is required",
                "endpoint",
            )
        object.__setattr__(self, "hosts", hosts)
        object.__setattr__(self, "srv_host", srv)
        object.__setattr__(self, "database", _required(self.database, "endpoint.database"))


@dataclass(frozen=True, slots=True)
class S3Endpoint:
    endpoint_url: str
    region: str
    bucket: str
    addressing_style: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "endpoint_url", _https(self.endpoint_url, "endpoint.endpoint_url"))
        object.__setattr__(self, "region", _required(self.region, "endpoint.region"))
        object.__setattr__(self, "bucket", _required(self.bucket, "endpoint.bucket"))
        if self.addressing_style not in {"PATH", "VIRTUAL_HOST"}:
            raise validation_error(
                "L1-INVALID-ENDPOINT", "invalid addressing_style", "endpoint.addressing_style"
            )


@dataclass(frozen=True, slots=True)
class GoogleDriveEndpoint:
    shared_drive_id: str | None = None
    # Legacy v1 fields remain readable while new producers emit shared_drive_id only.
    drive_id: str | None = None
    root_folder_id: str | None = None

    def __post_init__(self) -> None:
        values = tuple(
            value.strip()
            for value in (self.shared_drive_id, self.drive_id, self.root_folder_id)
            if value and value.strip()
        )
        if len(values) > 1:
            raise validation_error(
                "L1-INVALID-ENDPOINT",
                "shared drive identifiers are mutually exclusive",
                "endpoint",
            )
        if self.shared_drive_id is not None:
            object.__setattr__(
                self,
                "shared_drive_id",
                _required(self.shared_drive_id, "endpoint.shared_drive_id"),
            )


@dataclass(frozen=True, slots=True)
class RestOpenApiEndpoint:
    base_url: str
    openapi_url: str | None = None
    openapi_inline_ref: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "base_url", _https(self.base_url, "endpoint.base_url"))
        if bool(self.openapi_url) == bool(self.openapi_inline_ref):
            raise validation_error(
                "L1-INVALID-ENDPOINT",
                "exactly one OpenAPI URL or inline reference is required",
                "endpoint",
            )
        if self.openapi_url:
            object.__setattr__(
                self, "openapi_url", _https(self.openapi_url, "endpoint.openapi_url")
            )
        if self.openapi_inline_ref:
            object.__setattr__(
                self,
                "openapi_inline_ref",
                _required(self.openapi_inline_ref, "endpoint.openapi_inline_ref"),
            )


@dataclass(frozen=True, slots=True)
class McpServerEndpoint:
    server_url: str
    transport: str = "STREAMABLE_HTTP"

    def __post_init__(self) -> None:
        object.__setattr__(self, "server_url", _https(self.server_url, "endpoint.server_url"))
        if self.transport != "STREAMABLE_HTTP":
            raise validation_error(
                "L1-INVALID-ENDPOINT", "transport must be STREAMABLE_HTTP", "endpoint.transport"
            )


Endpoint = (
    PostgreSQLEndpoint
    | MongoDBEndpoint
    | S3Endpoint
    | GoogleDriveEndpoint
    | RestOpenApiEndpoint
    | McpServerEndpoint
)
