"""DRAFT V1 snapshot authority contracts for L4-M06."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .common import (
    AuthorityBudgetV1,
    AuthorizationContextV1,
    SafeErrorV1,
    Sha256,
    StrictContract,
    Text,
    VerifiedSnapshotBindingV1,
    VersionedRefV1,
)


class CurrentSnapshotIntentV1(StrictContract):
    mode: Literal["CURRENT"] = "CURRENT"
    scope_key: Text
    expected_head_token: Text | None = None


class PinnedSnapshotIntentV1(StrictContract):
    mode: Literal["PINNED_MANIFEST"] = "PINNED_MANIFEST"
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    historical_access_reason: Text
    permission_ref: Text


class RevalidationIntentV1(StrictContract):
    mode: Literal["REVALIDATE"] = "REVALIDATE"
    binding: VerifiedSnapshotBindingV1


SnapshotIntentV1 = Annotated[
    CurrentSnapshotIntentV1 | PinnedSnapshotIntentV1 | RevalidationIntentV1,
    Field(discriminator="mode"),
]


class AuthorityCapabilityV1(StrictContract):
    producer_contract: Text
    producer_version: Text
    producer_checksum: Sha256
    state: Literal["AVAILABLE", "DEGRADED", "NOT_READY", "UNSUPPORTED"]
    supported_operations: tuple[Literal["RESOLVE_CURRENT", "VERIFY_PINNED", "REVALIDATE"], ...]
    supported_selector_modes: tuple[Literal["CURRENT", "PINNED_MANIFEST"], ...]
    receipt_attestation: Literal["COMPLETE", "INCOMPLETE", "ABSENT"]
    safe_detail_code: str | None = Field(default=None, max_length=128)


class SnapshotAuthorityRequestV1(StrictContract):
    contract: Literal["data-platform.l4.m06.snapshot-authority-request.v1"] = (
        "data-platform.l4.m06.snapshot-authority-request.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    operation: Literal["RESOLVE_CURRENT", "VERIFY_PINNED", "REVALIDATE"]
    authorization: AuthorizationContextV1
    intent: SnapshotIntentV1
    capability: AuthorityCapabilityV1
    budget: AuthorityBudgetV1

    @model_validator(mode="after")
    def coherent_request(self) -> Self:
        expected = {
            "RESOLVE_CURRENT": "CURRENT",
            "VERIFY_PINNED": "PINNED_MANIFEST",
            "REVALIDATE": "REVALIDATE",
        }[self.operation]
        if self.intent.mode != expected:
            raise ValueError("operation and intent disagree")
        scope = (
            self.intent.binding.scope_key
            if self.intent.mode == "REVALIDATE"
            else self.intent.scope_key
        )
        organization = (
            self.intent.binding.organization_id
            if self.intent.mode == "REVALIDATE"
            else self.authorization.organization_id
        )
        if (
            scope not in self.authorization.permitted_scope_keys
            or organization != self.authorization.organization_id
        ):
            raise ValueError("intent is outside authorized context")
        if self.operation not in self.capability.supported_operations:
            raise ValueError("operation is unsupported")
        return self


AuthorityStatus = Literal[
    "SUCCEEDED",
    "STILL_ELIGIBLE",
    "RETRY_WHOLE_REQUEST",
    "NOT_FOUND",
    "NOT_READY",
    "DENIED",
    "STALE_PIN",
    "REVOKED",
    "RECEIPT_NOT_COMPLETED",
    "CHECKSUM_MISMATCH",
    "STORE_UNAVAILABLE",
    "DEADLINE_EXCEEDED",
    "BUDGET_EXHAUSTED",
]


class SnapshotAuthorityResultV1(StrictContract):
    contract: Literal["data-platform.l4.m06.snapshot-authority-result.v1"] = (
        "data-platform.l4.m06.snapshot-authority-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    operation: Literal["RESOLVE_CURRENT", "VERIFY_PINNED", "REVALIDATE"]
    status: AuthorityStatus
    policy_ref: VersionedRefV1
    binding: VerifiedSnapshotBindingV1 | None
    safe_error: SafeErrorV1 | None
    attempt_count: int = Field(ge=0, le=3)
    port_call_count: int = Field(ge=0, le=3)

    @model_validator(mode="after")
    def coherent_result(self) -> Self:
        success = self.status in {"SUCCEEDED", "STILL_ELIGIBLE"}
        if success != (self.binding is not None) or success == (self.safe_error is not None):
            raise ValueError("authority result payload disagrees with status")
        if self.port_call_count > self.attempt_count:
            raise ValueError("calls cannot exceed attempts")
        return self


__all__ = [name for name in globals() if name.endswith("V1")]
