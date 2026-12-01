"""DRAFT metadata-only hit authorization contracts."""

from typing import Literal

from pydantic import Field

from .common import ReasonCode, Sha256, StrictContract, Text


class HitDescriptorV1(StrictContract):
    hit_id: Text
    producer_id: Text
    organization_id: Text
    scope: Text
    manifest_id: Text
    artifact_id: Text
    artifact_checksum: Sha256
    membership_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    classification: Text
    source_id: Text | None = None
    asset_id: Text | None = None
    field_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    context_fingerprint: Sha256


class HitPolicyDecisionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    record_type: Literal["HIT_POLICY_DECISION"] = "HIT_POLICY_DECISION"
    request_id: Text
    attempt_id: Text
    context_fingerprint: Sha256
    hit_id: Text
    producer_id: Text
    descriptor_fingerprint: Sha256
    decision: Literal["ALLOW", "DENY"]
    reason_code: ReasonCode


__all__ = ["HitDescriptorV1", "HitPolicyDecisionV1"]
