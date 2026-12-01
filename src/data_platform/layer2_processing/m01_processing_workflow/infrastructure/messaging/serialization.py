"""Strict JSON serialization for the M01 public protocol."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

from data_platform.layer2_processing.m01_processing_workflow.domain.errors import QuarantineError
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
    WorkflowControlCommandV1,
)

_MODELS: Mapping[str, type[BaseModel]] = {
    "PROCESSING_STEP_COMMAND": ProcessingStepCommandV1,
    "PROCESSING_STEP_STATUS": ProcessingStepStatusV1,
    "WORKFLOW_CONTROL_COMMAND": WorkflowControlCommandV1,
}
_FORBIDDEN_KEYS = frozenset(
    {
        "raw_payload",
        "content",
        "bytes",
        "document",
        "records",
        "extracted_text",
        "normalized_records",
        "embedding",
        "secret",
        "credential",
    }
)


def _reject_prohibited(value: object) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in _FORBIDDEN_KEYS:
                raise QuarantineError("L2-M01-PROHIBITED-PAYLOAD")
            _reject_prohibited(child)
    elif isinstance(value, list):
        for child in value:
            _reject_prohibited(child)


def serialize_message(message: BaseModel) -> bytes:
    payload = message.model_dump(mode="json", exclude_none=False)
    _reject_prohibited(payload)
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def deserialize_message(payload: bytes) -> BaseModel:
    try:
        document: Any = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise QuarantineError("L2-M01-INVALID-JSON") from error
    if not isinstance(document, dict):
        raise QuarantineError("L2-M01-INVALID-MESSAGE")
    _reject_prohibited(document)
    version = document.get("schema_version")
    if version != "1.0":
        raise QuarantineError("L2-M01-UNSUPPORTED-CONTRACT")
    model = _MODELS.get(str(document.get("message_type")))
    if model is None:
        raise QuarantineError("L2-M01-UNSUPPORTED-MESSAGE")
    return model.model_validate(document)


__all__ = ["deserialize_message", "serialize_message"]
