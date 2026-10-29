"""Strict M01/M02 JSON serialization with content/secret exclusion."""

import json
from typing import Any

from pydantic import ValidationError

from data_platform.layer2.database_api_mcp_ingestion.domain.errors import IngestionError
from data_platform.layer2.processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)

FORBIDDEN_KEYS = frozenset(
    {
        "raw_document",
        "records",
        "content",
        "bytes",
        "secret",
        "credential",
        "atlas_uri",
        "connection_string",
    }
)


def _reject(value: object) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in FORBIDDEN_KEYS:
                raise IngestionError("L2-M02-PROHIBITED-PAYLOAD", "QUARANTINED")
            _reject(child)
    elif isinstance(value, list):
        for child in value:
            _reject(child)


def deserialize_command(payload: bytes) -> ProcessingStepCommandV1:
    try:
        document: Any = json.loads(payload)
        if not isinstance(document, dict):
            raise ValueError("not an object")
        _reject(document)
        command = ProcessingStepCommandV1.model_validate(document)
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, ValueError) as error:
        if isinstance(error, IngestionError):
            raise
        raise IngestionError("L2-M02-INVALID-COMMAND", "QUARANTINED") from error
    if command.schema_version != "1.0":
        raise IngestionError("L2-M02-UNSUPPORTED-CONTRACT", "QUARANTINED")
    return command


def serialize_status(status: ProcessingStepStatusV1) -> bytes:
    document = status.model_dump(mode="json", exclude_none=False)
    _reject(document)
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode()


def serialize_safe_mapping(value: dict[str, object]) -> bytes:
    _reject(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


__all__ = ["FORBIDDEN_KEYS", "deserialize_command", "serialize_safe_mapping", "serialize_status"]
