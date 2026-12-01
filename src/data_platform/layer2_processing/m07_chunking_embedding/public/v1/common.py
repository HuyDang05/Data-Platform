"""Strict public primitives owned by L2-M07."""

from enum import StrEnum
from typing import Literal

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1


class InputMode(StrEnum):
    DOCUMENT_TEXT = "DOCUMENT_TEXT"
    RECORD_TEXT = "RECORD_TEXT"
    SEMANTIC_TEXT = "SEMANTIC_TEXT"


class Sensitivity(StrEnum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


class ContentState(StrEnum):
    GENERATED = "GENERATED"
    VALIDATED = "VALIDATED"
    SKIPPED_LOW_VALUE = "SKIPPED_LOW_VALUE"
    FAILED = "FAILED"


class EmbeddingState(StrEnum):
    NOT_REQUESTED = "NOT_REQUESTED"
    QUEUED = "QUEUED"
    EMBEDDED = "EMBEDDED"
    NOT_EMBEDDED_POLICY = "NOT_EMBEDDED_POLICY"
    FAILED = "FAILED"


class SetState(StrEnum):
    DRAFT = "DRAFT"
    READY = "READY"
    COMMITTED = "COMMITTED"
    SUPERSEDED = "SUPERSEDED"


class ExecutionKind(StrEnum):
    REAL_MODEL = "REAL_MODEL"
    DEVELOPMENT_LOCAL = "DEVELOPMENT_LOCAL"
    TEST_FAKE = "TEST_FAKE"
    LEXICAL = "LEXICAL"


class ProtectedPayloadRefV1(StrictContract):
    payload_ref: str = Field(min_length=1, max_length=1024)
    payload_checksum: Sha256
    encryption_key_ref: str = Field(min_length=1, max_length=256)


ErrorCode = Literal[
    "L2-EMBEDDING-PROFILE-MISSING",
    "CAPABILITY_UNAVAILABLE",
    "L2-EMBEDDING-DIMENSION-MISMATCH",
    "PROFILE_FINGERPRINT_MISMATCH",
    "CACHE_CORRUPT",
    "OVERSIZE_MODEL_LIMIT",
    "TOKEN_BUDGET_CONFLICT",
    "EVIDENCE_UNRESOLVABLE",
    "RESOURCE_LIMIT",
    "ACCESS_DENIED",
    "STALE_INPUT",
    "RESPONSE_INTEGRITY_FAILURE",
]

__all__ = [
    "ContentState",
    "EmbeddingState",
    "ErrorCode",
    "ExactRefV1",
    "ExecutionKind",
    "InputMode",
    "ProtectedPayloadRefV1",
    "Sensitivity",
    "SetState",
    "Sha256",
    "StrictContract",
]
