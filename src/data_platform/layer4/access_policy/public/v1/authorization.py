"""DRAFT verified principal and canonical authorization context contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import Sha256, StrictContract, Text


class VerifiedPrincipalV1(StrictContract):
    principal_id: Text
    organization_id: Text
    roles: tuple[Text, ...] = Field(default=(), max_length=100)
    scopes: tuple[Text, ...] = Field(default=(), max_length=100)
    authentication_method: Text
    verified_at: datetime


class AuthorizedQueryContextV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    attempt_id: Text
    attempt_number: int = Field(ge=0, le=1)
    principal_id: Text
    organization_id: Text
    purpose: Text
    policy_id: Text
    policy_revision: int = Field(ge=1)
    policy_checksum: Sha256
    decision: Literal["ALLOW", "ALLOW_WITH_MASKING"]
    scopes: tuple[Text, ...] = Field(min_length=1, max_length=4)
    modes: tuple[Text, ...] = Field(default=(), max_length=100)
    asset_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    source_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    classifications: tuple[Text, ...] = Field(default=(), max_length=100)
    field_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    row_rule_refs: tuple[Text, ...] = Field(default=(), max_length=100)
    historical_access: bool = False
    snapshot_mode: Literal["CURRENT", "PINNED"]
    manifest_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    obligation_ids: tuple[Text, ...] = Field(default=(), max_length=64)
    issued_at: datetime
    deadline_at: datetime
    context_fingerprint: Sha256

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.deadline_at <= self.issued_at:
            raise ValueError("deadline must be after issuance")
        if self.snapshot_mode == "PINNED" and not self.manifest_ids:
            raise ValueError("PINNED requires manifest IDs")
        return self


__all__ = ["AuthorizedQueryContextV1", "VerifiedPrincipalV1"]
