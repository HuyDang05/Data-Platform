"""DRAFT policy snapshot and PRE decision contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import ContractVersion, ReasonCode, Sha256, StrictContract, Text

Decision = Literal["DENY", "ALLOW", "ALLOW_WITH_MASKING"]


class TypedGrantSetV1(StrictContract):
    scopes: tuple[Text, ...] = Field(default=(), max_length=4)
    modes: tuple[Text, ...] = Field(default=(), max_length=100)
    asset_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    source_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    classifications: tuple[Text, ...] = Field(default=(), max_length=100)
    field_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    row_rule_refs: tuple[Text, ...] = Field(default=(), max_length=100)
    historical_access: bool = False


class ObligationV1(StrictContract):
    obligation_id: Text
    kind: Literal["MASK", "DROP", "AUDIT"]
    method_ref: Text | None = None
    required: bool = True


class PolicySnapshotV1(StrictContract):
    policy_id: Text
    revision: int = Field(ge=1)
    checksum: Sha256
    organization_id: Text
    effective_from: datetime
    effective_until: datetime
    active: bool
    revoked_at: datetime | None = None
    source_kind: Literal["OWNER", "POC_FIXTURE"]
    owner_contract_version: ContractVersion
    purposes: tuple[Text, ...] = Field(min_length=1, max_length=100)
    grants: TypedGrantSetV1
    obligations: tuple[ObligationV1, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def valid_window(self) -> Self:
        if self.effective_until <= self.effective_from:
            raise ValueError("policy effectivity window must be increasing")
        return self


class PolicyDecisionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    attempt_id: Text
    policy: PolicySnapshotV1
    decision: Decision
    reason_code: ReasonCode
    effective_grants: TypedGrantSetV1 = TypedGrantSetV1()
    obligations: tuple[ObligationV1, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def deny_carries_no_authority(self) -> Self:
        if self.decision == "DENY" and (
            self.effective_grants != TypedGrantSetV1() or self.obligations
        ):
            raise ValueError("DENY cannot carry grants or obligations")
        return self


__all__ = ["Decision", "ObligationV1", "PolicyDecisionV1", "PolicySnapshotV1", "TypedGrantSetV1"]
