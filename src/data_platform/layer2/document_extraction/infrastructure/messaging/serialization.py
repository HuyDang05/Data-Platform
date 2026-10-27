"""Strict M01 command/status serialization with body and secret rejection."""

import json

from data_platform.layer2.processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)

PROHIBITED_KEYS = frozenset(
    {"document_body", "raw_body", "content", "credential", "password", "token", "secret"}
)


def _reject_prohibited(value: object) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in PROHIBITED_KEYS:
                raise ValueError("prohibited body or secret field")
            _reject_prohibited(item)
    elif isinstance(value, list):
        for item in value:
            _reject_prohibited(item)


def deserialize_command(payload: bytes) -> ProcessingStepCommandV1:
    value = json.loads(payload)
    _reject_prohibited(value)
    return ProcessingStepCommandV1.model_validate(value)


def serialize_status(status: ProcessingStepStatusV1) -> bytes:
    value = status.model_dump(mode="json")
    _reject_prohibited(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


__all__ = ["PROHIBITED_KEYS", "deserialize_command", "serialize_status"]
