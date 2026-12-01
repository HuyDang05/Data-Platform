"""Strict shared DRAFT V1 values for L4-M06."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Text = Annotated[str, StringConstraints(min_length=1, max_length=512)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
ReasonCode = Annotated[str, StringConstraints(pattern=r"^L4-M06-[A-Z0-9-]+$", max_length=128)]
Classification = Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
Retryability = Literal[
    "NOT_RETRYABLE", "RETRY_AFTER_CONTEXT_CHANGE", "RETRY_AFTER_DEPENDENCY_READY"
]
OwnerCategory = Literal["L4_M01", "L4_M02", "L4_M06", "L4_M08", "L3_M04", "PLATFORM"]


class VersionedRefV1(StrictContract):
    id: Text
    version: int = Field(ge=1)
    checksum: Sha256


class PolicyRefV1(StrictContract):
    policy_id: Text
    version: int = Field(ge=1)
    checksum: Sha256


class AuthorizationFiltersV1(StrictContract):
    asset_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    source_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_types: tuple[Text, ...] | None = Field(default=None, max_length=32)
    classifications: tuple[Classification, ...] = Field(default=(), max_length=4)
    allowed_field_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    row_policy_checksum: Sha256 | None = None

    @model_validator(mode="after")
    def unique_sets(self) -> Self:
        values = (
            self.asset_ids,
            self.source_ids,
            self.document_ids,
            self.document_types or (),
            self.classifications,
            self.allowed_field_ids,
        )
        if any(len(value) != len(set(value)) for value in values):
            raise ValueError("authorization filters must be unique")
        return self


class AuthorizationContextV1(StrictContract):
    principal_id: Text
    organization_id: Text
    purpose_code: Text
    policy: PolicyRefV1 | VersionedRefV1
    permitted_scope_keys: tuple[Text, ...] = Field(min_length=1, max_length=4)
    filters: AuthorizationFiltersV1
    obligation_codes: tuple[Text, ...] = Field(default=(), max_length=32)

    @model_validator(mode="after")
    def unique_context(self) -> Self:
        if len(self.permitted_scope_keys) != len(set(self.permitted_scope_keys)) or len(
            self.obligation_codes
        ) != len(set(self.obligation_codes)):
            raise ValueError("authorization context values must be unique")
        return self


class VerifiedSnapshotBindingV1(StrictContract):
    binding_ref: Text
    organization_id: Text
    scope_key: Text
    selector_mode: Literal["CURRENT", "PINNED_MANIFEST"]
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Text
    receipt_checksum: Sha256
    eligibility: Literal["SERVING_ELIGIBLE"] = "SERVING_ELIGIBLE"
    head_token: Text
    store_projection_versions: dict[str, int] = Field(min_length=1, max_length=3)
    attestation_ref: Text

    @model_validator(mode="after")
    def valid_projection_versions(self) -> Self:
        if any(value < 1 for value in self.store_projection_versions.values()):
            raise ValueError("projection versions must be positive")
        return self


class SafeErrorV1(StrictContract):
    code: ReasonCode
    retryability: Retryability
    owner_category: OwnerCategory
    safe_detail_code: Annotated[str, StringConstraints(max_length=128)] | None = None


class AuthorityBudgetV1(StrictContract):
    remaining_deadline_ms: int = Field(ge=1)
    port_timeout_ms: int = Field(ge=10, le=5000)
    max_attempts: int = Field(ge=1, le=3)
    max_calls: int = Field(ge=1, le=3)


class ExecutionBudgetV1(AuthorityBudgetV1):
    max_pages: Literal[1] = 1


__all__ = [name for name in globals() if name.endswith("V1") or name in {"Text", "Sha256"}]
