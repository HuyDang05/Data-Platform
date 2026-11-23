"""DRAFT final authority revalidation contracts."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import ReasonCode, Sha256, StrictContract, Text

AuthorityState = Literal["STILL_ELIGIBLE", "CHANGED", "REVOKED", "UNVERIFIABLE"]


class PinStateV1(StrictContract):
    manifest_id: Text
    state: AuthorityState


class RevalidationResultV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    record_type: Literal["REVALIDATION_RESULT"] = "REVALIDATION_RESULT"
    request_id: Text
    attempt_id: Text
    attempt_number: int = Field(ge=0, le=1)
    policy_id: Text
    observed_policy_revision: int = Field(ge=1)
    observed_policy_checksum: Sha256
    policy_state: AuthorityState
    pin_states: tuple[PinStateV1, ...] = Field(default=(), max_length=100)
    outcome: Literal["RELEASE", "RETRY_WHOLE_REQUEST", "DENY"]
    reason_code: ReasonCode
    observed_at: datetime


__all__ = ["AuthorityState", "PinStateV1", "RevalidationResultV1"]
