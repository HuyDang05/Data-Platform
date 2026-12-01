"""Safe error contract compatible with the shared public envelope."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import field_validator

from data_platform.shared.contracts.errors import ErrorEnvelope

SafeErrorCode = Literal[
    "L4_AUTH_REQUIRED",
    "L4_ACCESS_DENIED",
    "L4_POLICY_UNAVAILABLE",
    "L4_INVALID_REQUEST",
    "L4_BUDGET_EXCEEDED",
    "L4_RATE_LIMITED",
    "L4_SNAPSHOT_UNAVAILABLE",
    "L4_SNAPSHOT_REVOKED",
    "L4_PIN_STALE",
    "L4_CURSOR_INVALID",
    "L4_FILTER_UNSUPPORTED",
    "L4_STORE_UNAVAILABLE",
    "L4_EVIDENCE_GAP",
    "L4_AUDIT_UNAVAILABLE",
    "L4_DEADLINE_EXCEEDED",
    "L4_INTERNAL_ERROR",
]


class SafeErrorV1(ErrorEnvelope):
    producer: Literal["data-platform.layer4.m01"] = "data-platform.layer4.m01"
    code: SafeErrorCode
    details: dict[str, Any] | None = None

    @field_validator("details")
    @classmethod
    def details_are_allowlisted(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None and (
            not set(value).issubset({"field", "dependency", "capability", "retry_after_seconds"})
            or len(value) > 4
        ):
            raise ValueError("unsafe error detail")
        return value


__all__ = ["SafeErrorCode", "SafeErrorV1"]
