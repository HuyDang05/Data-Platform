"""L1-C03 descriptor and M01 consumer-request contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from .common import AdapterPinV1, SourceType, StrictContract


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


class DescriptorOperation(StrEnum):
    SELECT_FOR_NEW_CONFIG = "SELECT_FOR_NEW_CONFIG"
    GET_EXACT = "GET_EXACT"


class AdapterDescriptorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    adapter_key: Literal[
        "postgresql", "mongodb", "s3-compatible", "google-drive-metadata", "rest-openapi", "mcp"
    ]
    adapter_version: str = Field(
        pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?$"
    )
    source_type: SourceType
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: AdapterStatus
    capabilities: frozenset[AdapterCapability]
    supported_config_versions: frozenset[str]
    supported_manifest_versions: frozenset[str] = frozenset()
    supported_protocol_versions: frozenset[str] = frozenset()
    minimum_runtime_version: str = Field(min_length=1)
    deprecation_warning: str | None = None


class AdapterDescriptorRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    operation: DescriptorOperation
    source_type: SourceType
    required_major: int | None = Field(default=None, ge=1)
    adapter_pin: AdapterPinV1 | None = None

    @model_validator(mode="after")
    def validate_operation_fields(self) -> "AdapterDescriptorRequestV1":
        selecting = self.operation is DescriptorOperation.SELECT_FOR_NEW_CONFIG
        if selecting != (self.required_major is not None) or selecting == (
            self.adapter_pin is not None
        ):
            raise ValueError("operation requires exactly its matching selector")
        return self
