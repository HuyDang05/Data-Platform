"""Reference-only message serialization."""

import json

from data_platform.layer2.processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)


def decode_command(payload: bytes) -> ProcessingStepCommandV1:
    return ProcessingStepCommandV1.model_validate_json(payload)


def encode_status(status: ProcessingStepStatusV1) -> bytes:
    value = status.model_dump(mode="json", exclude_none=True)
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


__all__ = ["decode_command", "encode_status"]
