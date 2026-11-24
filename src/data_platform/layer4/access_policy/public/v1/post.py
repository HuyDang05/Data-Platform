"""DRAFT POST enforcement contracts."""

from typing import Any, Literal

from pydantic import Field

from .common import Sha256, StrictContract, Text


class RedactionActionV1(StrictContract):
    target_id: Text
    pointer: str = Field(max_length=2048, pattern=r"^(?:/(?:[^~/]|~[01])*)*$")
    action: Literal["MASK", "DROP"]
    method_ref: Text | None = None
    required: bool = True


class ActionReceiptV1(RedactionActionV1):
    applied: Literal[True] = True


class PostEnforcementResultV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    record_type: Literal["POST_ENFORCEMENT_RESULT"] = "POST_ENFORCEMENT_RESULT"
    request_id: Text
    attempt_id: Text
    context_fingerprint: Sha256
    m07_contract_version: Literal["1.0"] = "1.0"
    m07_contract_checksum: Sha256
    input_fingerprint: Sha256
    output_fingerprint: Sha256
    final_status: Literal["DENIED", "INSUFFICIENT", "PARTIAL", "NO_MATCH", "ANSWERED"]
    transformed_output: dict[str, Any]
    action_receipts: tuple[ActionReceiptV1, ...] = Field(default=(), max_length=5000)
    removed_support_ids: tuple[Text, ...] = Field(default=(), max_length=5000)
    leak_scan_passed: Literal[True] = True


__all__ = ["ActionReceiptV1", "PostEnforcementResultV1", "RedactionActionV1"]
