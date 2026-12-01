"""DRAFT safe audit projection."""

from typing import Literal

from pydantic import Field

from .common import EvidenceClassification, ReasonCode, Sha256, StrictContract, Text


class SafeAuditProjectionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    record_type: Literal["SAFE_AUDIT_PROJECTION"] = "SAFE_AUDIT_PROJECTION"
    request_id: Text
    attempt_id: Text
    correlation_id: Text
    principal_id: Text
    organization_id: Text
    policy_id: Text
    policy_revision: int = Field(ge=1)
    policy_checksum: Sha256
    decision: Literal["DENY", "ALLOW", "ALLOW_WITH_MASKING"]
    outcome: Literal["DENIED", "INSUFFICIENT", "PARTIAL", "NO_MATCH", "ANSWERED", "RETRY_REQUESTED"]
    producer_ids: tuple[Text, ...] = Field(default=(), max_length=20)
    allowed_hit_count: int = Field(ge=0, le=500)
    denied_hit_count: int = Field(ge=0, le=500)
    mask_count: int = Field(ge=0, le=5000)
    drop_count: int = Field(ge=0, le=5000)
    reason_codes: tuple[ReasonCode, ...] = Field(default=(), max_length=64)
    timing_bucket: Literal["LT_10MS", "LT_50MS", "LT_100MS", "LT_500MS", "GTE_500MS"]
    evidence_classification: EvidenceClassification


__all__ = ["SafeAuditProjectionV1"]
