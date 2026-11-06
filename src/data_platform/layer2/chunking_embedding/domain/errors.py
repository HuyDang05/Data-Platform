"""Stable L2-M07 domain failures.

Domain failures carry only bounded codes and safe metadata.  Text, vectors and
provider secrets must never be attached to an exception.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class M07ErrorCode(StrEnum):
    PROFILE_MISSING = "L2-EMBEDDING-PROFILE-MISSING"
    CAPABILITY_UNAVAILABLE = "CAPABILITY_UNAVAILABLE"
    DIMENSION_MISMATCH = "L2-EMBEDDING-DIMENSION-MISMATCH"
    PROFILE_FINGERPRINT_MISMATCH = "PROFILE_FINGERPRINT_MISMATCH"
    CACHE_CORRUPT = "CACHE_CORRUPT"
    OVERSIZE_MODEL_LIMIT = "OVERSIZE_MODEL_LIMIT"
    TOKEN_BUDGET_CONFLICT = "TOKEN_BUDGET_CONFLICT"  # noqa: S105 - stable error code
    EVIDENCE_UNRESOLVABLE = "EVIDENCE_UNRESOLVABLE"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"
    ACCESS_DENIED = "ACCESS_DENIED"
    STALE_INPUT = "STALE_INPUT"
    RESPONSE_INTEGRITY_FAILURE = "RESPONSE_INTEGRITY_FAILURE"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    VECTOR_INVALID = "VECTOR_INVALID"


@dataclass(frozen=True, slots=True)
class M07DomainError(ValueError):
    code: M07ErrorCode
    retryable: bool = False
    incident_ref: str | None = None
    safe_details: Mapping[str, str | int | bool] | None = None

    def __str__(self) -> str:
        return self.code.value


__all__ = ["M07DomainError", "M07ErrorCode"]
