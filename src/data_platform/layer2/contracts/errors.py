"""Stable Layer 2 intake errors."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum

from data_platform.shared.kernel.errors import ErrorDetail, PlatformError


class Layer2ErrorCode(StrEnum):
    L2_CONTRACT_INVALID = "L2_CONTRACT_INVALID"
    L2_SCHEMA_VERSION_UNSUPPORTED = "L2_SCHEMA_VERSION_UNSUPPORTED"
    L2_TENANT_MISMATCH = "L2_TENANT_MISMATCH"
    L2_ASSET_ID_MISMATCH = "L2_ASSET_ID_MISMATCH"
    L2_ASSET_VERSION_MISMATCH = "L2_ASSET_VERSION_MISMATCH"
    L2_PLAN_VERSION_MISMATCH = "L2_PLAN_VERSION_MISMATCH"
    L2_CATALOG_REFERENCE_MISMATCH = "L2_CATALOG_REFERENCE_MISMATCH"
    L2_PLAN_NOT_FOUND = "L2_PLAN_NOT_FOUND"
    L2_PLAN_NOT_READY = "L2_PLAN_NOT_READY"
    L2_TRUST_STATE_BLOCKED = "L2_TRUST_STATE_BLOCKED"
    L2_PLAN_FINGERPRINT_INVALID = "L2_PLAN_FINGERPRINT_INVALID"
    L2_PROCESSOR_UNSUPPORTED = "L2_PROCESSOR_UNSUPPORTED"
    L2_PROCESSOR_REVOKED = "L2_PROCESSOR_REVOKED"
    L2_PLAN_READ_UNAVAILABLE = "L2_PLAN_READ_UNAVAILABLE"
    L2_IDEMPOTENCY_CONFLICT = "L2_IDEMPOTENCY_CONFLICT"
    L2_INTERNAL_ERROR = "L2_INTERNAL_ERROR"


class Layer2Error(PlatformError):
    def __init__(
        self,
        code: Layer2ErrorCode | str,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(
            code=str(code),
            message=message,
            retryable=retryable,
            details=details,
        )


class Layer2ContractError(Layer2Error):
    pass
