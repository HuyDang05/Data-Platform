"""Atomic publication coordination contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import AdapterPinV1, StrictContract


class M03PublicationFactV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    validation_run_id: UUID
    validation_status: Literal["SUCCEEDED"] = "SUCCEEDED"
    discovery_run_id: UUID
    discovery_status: Literal["SUCCEEDED"] = "SUCCEEDED"
    candidate_id: UUID
    candidate_status: Literal["READY"] = "READY"
    candidate_observed_at: datetime
    config_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    structure_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    fingerprint_algorithm: Literal["sha256-canonical-json-v1"] = "sha256-canonical-json-v1"
    change_type: Literal["INITIAL", "NON_BREAKING", "BREAKING", "CONFIG_ONLY"]
    adapter_pin: AdapterPinV1
    adapter_status: Literal["ENABLED", "DEPRECATED"]
    validation_policy_version: str = Field(min_length=1)
    discovery_policy_version: str = Field(min_length=1)
    breaking_acknowledgement_required: bool
    breaking_acknowledged: bool

    @model_validator(mode="after")
    def breaking_is_acknowledged(self) -> M03PublicationFactV1:
        if self.change_type == "BREAKING" and not (
            self.breaking_acknowledgement_required and self.breaking_acknowledged
        ):
            raise ValueError("breaking publication requires acknowledgement")
        return self


class ReferenceRevokeOutcomeV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    outcome_id: UUID
    intent_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID | None
    status: Literal["ACCEPTED", "REVOKED", "FAILED"]
    affected_reference_ids: tuple[UUID, ...]
    affected_reference_count: int = Field(ge=0)
    remaining_active_count: int = Field(ge=0)
    aggregate_version: int = Field(ge=1)
    error_code: str | None = Field(default=None, max_length=64)
    request_id: UUID
    correlation_id: UUID
    occurred_at: datetime

    @model_validator(mode="after")
    def counts_and_status_are_truthful(self) -> ReferenceRevokeOutcomeV2:
        if self.affected_reference_count != len(self.affected_reference_ids):
            raise ValueError("affected reference count mismatch")
        if self.status == "REVOKED" and (self.remaining_active_count or self.error_code):
            raise ValueError("revoked outcome must be complete and successful")
        if self.status == "FAILED" and self.error_code is None:
            raise ValueError("failed outcome requires an error code")
        return self
