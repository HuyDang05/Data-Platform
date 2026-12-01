"""L1-C10 public reader boundary; payload exists only on ReaderPageV1."""

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from .common import AdapterPinV1, StrictContract
from .discovery import ProviderCursorV1


class ReaderCapability(StrEnum):
    READ_RECORDS = "READ_RECORDS"
    READ_OBJECT_BYTES = "READ_OBJECT_BYTES"
    READ_API_OPERATION = "READ_API_OPERATION"
    READ_MCP_RESOURCE = "READ_MCP_RESOURCE"
    CALL_MCP_TOOL = "CALL_MCP_TOOL"


class ReferenceStatus(StrEnum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class ReferenceBindingV1(StrictContract):
    reference_id: UUID
    source_id: UUID
    config_version_id: UUID
    adapter_pin: AdapterPinV1
    capability: ReaderCapability
    scope_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: ReferenceStatus
    expires_at: datetime


class OpenReaderV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["OPEN_READER"] = "OPEN_READER"
    reference: ReferenceBindingV1


class ReaderHandleV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["READER_HANDLE"] = "READER_HANDLE"
    reader_handle_id: UUID
    reference: ReferenceBindingV1


class ReaderPageV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["READER_PAGE"] = "READER_PAGE"
    reader_handle_id: UUID
    items: tuple[dict[str, Any], ...]
    next_cursor: ProviderCursorV1 | None


class CloseReaderV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["CLOSE_READER"] = "CLOSE_READER"
    reader_handle_id: UUID
