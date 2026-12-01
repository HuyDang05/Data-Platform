"""Framework-free connector descriptor values and invariants."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

_SEMVER = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?$")
_CHECKSUM = re.compile(r"^[a-f0-9]{64}$")


class SourceType(StrEnum):
    POSTGRESQL = "POSTGRESQL"
    MONGODB = "MONGODB"
    S3_COMPATIBLE = "S3_COMPATIBLE"
    GOOGLE_DRIVE = "GOOGLE_DRIVE"
    REST_OPENAPI = "REST_OPENAPI"
    MCP_SERVER = "MCP_SERVER"


class AdapterStatus(StrEnum):
    ENABLED = "ENABLED"
    DEPRECATED = "DEPRECATED"
    DISABLED = "DISABLED"


class AdapterCapability(StrEnum):
    VALIDATE_CONNECTION = "VALIDATE_CONNECTION"
    DISCOVER_STRUCTURE = "DISCOVER_STRUCTURE"
    READ_RECORDS = "READ_RECORDS"
    READ_OBJECT_BYTES = "READ_OBJECT_BYTES"
    READ_API_OPERATION = "READ_API_OPERATION"
    READ_MCP_RESOURCE = "READ_MCP_RESOURCE"
    CALL_MCP_TOOL = "CALL_MCP_TOOL"


@dataclass(frozen=True, order=True, slots=True)
class SemanticVersion:
    major: int
    minor: int
    patch: int
    original: str

    @classmethod
    def parse(cls, value: str) -> SemanticVersion:
        match = _SEMVER.fullmatch(value)
        if match is None:
            raise ValueError("adapter version must be semantic version")
        return cls(int(match.group(1)), int(match.group(2)), int(match.group(3)), value)


@dataclass(frozen=True, slots=True)
class AdapterPin:
    key: str
    version: str
    checksum: str

    def __post_init__(self) -> None:
        if not self.key.strip() or _SEMVER.fullmatch(self.version) is None:
            raise ValueError("adapter pin identity is invalid")
        if _CHECKSUM.fullmatch(self.checksum) is None:
            raise ValueError("adapter checksum must be lowercase SHA-256")


@dataclass(frozen=True, slots=True)
class AdapterDescriptor:
    key: str
    version: str
    source_type: SourceType
    checksum: str
    status: AdapterStatus
    capabilities: frozenset[AdapterCapability]
    supported_config_versions: frozenset[str]
    supported_manifest_versions: frozenset[str] = frozenset()
    supported_protocol_versions: frozenset[str] = frozenset()
    minimum_runtime_version: str = "3.12"
    deprecation_warning: str | None = None

    def __post_init__(self) -> None:
        AdapterPin(self.key, self.version, self.checksum)
        if not self.supported_config_versions:
            raise ValueError("at least one config version is required")
        if self.status is AdapterStatus.DEPRECATED and not self.deprecation_warning:
            raise ValueError("deprecated descriptors require a warning")

    @property
    def semantic_version(self) -> SemanticVersion:
        return SemanticVersion.parse(self.version)

    @property
    def pin(self) -> AdapterPin:
        return AdapterPin(self.key, self.version, self.checksum)


@dataclass(frozen=True, slots=True)
class AdapterBinding:
    descriptor: AdapterDescriptor
    factory: Callable[[], object]
