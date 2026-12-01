"""Payload-safe, fail-closed error taxonomy for L3-M02 (no text, vector or secret in messages)."""

from __future__ import annotations


class VectorIndexError(Exception):
    code: str = "L3-M02-RETRYABLE-STORE"
    retryable: bool = False
    safe_message: str = "vector index operation rejected"

    def __init__(self, safe_message: str | None = None) -> None:
        if safe_message is not None:
            self.safe_message = safe_message
        super().__init__(f"{self.code}: {self.safe_message}")


class IntegrityConflict(VectorIndexError):
    code = "L3-M02-INTEGRITY-CONFLICT"
    safe_message = "immutable checksum or root conflict"


class TenantMismatch(VectorIndexError):
    code = "L3-M02-TENANT-MISMATCH"
    safe_message = "tenant binding mismatch"


class ReferenceGap(VectorIndexError):
    code = "L3-M02-REFERENCE-GAP"
    safe_message = "required reference is not verified"


class ProfileMismatch(VectorIndexError):
    code = "L3-M02-PROFILE-MISMATCH"
    safe_message = "embedding profile binding mismatch"


class DimensionMismatch(VectorIndexError):
    code = "L3-M02-DIMENSION-MISMATCH"
    safe_message = "vector dimension mismatch"


class NonFiniteVector(VectorIndexError):
    code = "L3-M02-NONFINITE-VECTOR"
    safe_message = "vector value is not finite or not normalized"


class IncompleteSet(VectorIndexError):
    code = "L3-M02-INCOMPLETE-SET"
    safe_message = "artifact page set is incomplete or does not reconcile"


class RetryableStoreError(VectorIndexError):
    code = "L3-M02-RETRYABLE-STORE"
    retryable = True
    safe_message = "vector store is temporarily unavailable"


class VisibilityConflict(VectorIndexError):
    code = "L3-M02-VISIBILITY-CONFLICT"
    safe_message = "visibility compare-and-swap conflict"


class HeadRegression(VectorIndexError):
    code = "L3-M02-HEAD-REGRESSION"
    safe_message = "manifest head cannot regress"


class ManifestNotVerified(VectorIndexError):
    code = "L3-M02-MANIFEST-NOT-VERIFIED"
    safe_message = "manifest is not fully materialized and verified"


class ReceiptMismatch(VectorIndexError):
    code = "L3-M02-RECEIPT-MISMATCH"
    safe_message = "completed receipt binding mismatch"


class Forbidden(VectorIndexError):
    code = "L3-M02-FORBIDDEN"
    safe_message = "access denied"


class VisibilityMismatch(VectorIndexError):
    code = "L3-M02-VISIBILITY-MISMATCH"
    safe_message = "visibility selector is not current or not authorized"


class QueryInvalid(VectorIndexError):
    code = "L3-M02-QUERY-INVALID"
    safe_message = "query vector is invalid for the pinned profile"


class NotReady(VectorIndexError):
    code = "L3-M02-NOT-READY"
    safe_message = "vector index capability is not ready"


WRITE_ERROR_CODES = frozenset(
    {
        "L3-M02-INTEGRITY-CONFLICT",
        "L3-M02-TENANT-MISMATCH",
        "L3-M02-REFERENCE-GAP",
        "L3-M02-PROFILE-MISMATCH",
        "L3-M02-DIMENSION-MISMATCH",
        "L3-M02-NONFINITE-VECTOR",
        "L3-M02-INCOMPLETE-SET",
        "L3-M02-RETRYABLE-STORE",
    }
)
SEARCH_ERROR_CODES = frozenset(
    {
        "L3-M02-FORBIDDEN",
        "L3-M02-TENANT-MISMATCH",
        "L3-M02-VISIBILITY-MISMATCH",
        "L3-M02-PROFILE-MISMATCH",
        "L3-M02-QUERY-INVALID",
        "L3-M02-NOT-READY",
        "L3-M02-RETRYABLE-STORE",
    }
)
VISIBILITY_ERROR_CODES = frozenset(
    {
        "L3-M02-VISIBILITY-CONFLICT",
        "L3-M02-HEAD-REGRESSION",
        "L3-M02-MANIFEST-NOT-VERIFIED",
        "L3-M02-RECEIPT-MISMATCH",
        "L3-M02-TENANT-MISMATCH",
        "L3-M02-RETRYABLE-STORE",
    }
)


def safe_code(error: BaseException, allowed: frozenset[str]) -> str:
    """Map any failure to an allowed public code; unknown failures are retryable store errors."""
    code = getattr(error, "code", None)
    return code if isinstance(code, str) and code in allowed else "L3-M02-RETRYABLE-STORE"


__all__ = [
    "SEARCH_ERROR_CODES",
    "VISIBILITY_ERROR_CODES",
    "WRITE_ERROR_CODES",
    "DimensionMismatch",
    "Forbidden",
    "HeadRegression",
    "IncompleteSet",
    "IntegrityConflict",
    "ManifestNotVerified",
    "NonFiniteVector",
    "NotReady",
    "ProfileMismatch",
    "QueryInvalid",
    "ReceiptMismatch",
    "ReferenceGap",
    "RetryableStoreError",
    "TenantMismatch",
    "VectorIndexError",
    "VisibilityConflict",
    "VisibilityMismatch",
    "safe_code",
]
