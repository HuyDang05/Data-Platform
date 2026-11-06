"""Stable domain errors for semantic enrichment."""

from enum import StrEnum


class SemanticErrorCode(StrEnum):
    UNSUPPORTED_SEMANTIC_SCHEMA = "UNSUPPORTED_SEMANTIC_SCHEMA"
    INVALID_TAXONOMY = "INVALID_TAXONOMY"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"
    INSUFFICIENT_SUPPORT = "INSUFFICIENT_SUPPORT"
    INTEGRITY_MISMATCH = "INTEGRITY_MISMATCH"
    ORGANIZATION_MISMATCH = "ORGANIZATION_MISMATCH"
    REFERENCE_REVOKED = "REFERENCE_REVOKED"
    CONFLICTING_POLICY = "CONFLICTING_POLICY"
    BOUNDED_WORK_EXCEEDED = "BOUNDED_WORK_EXCEEDED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    STALE_FENCE = "STALE_FENCE"
    STALE_REVIEW_OUTCOME = "STALE_REVIEW_OUTCOME"
    UNCERTAIN_PROVIDER_EFFECT = "UNCERTAIN_PROVIDER_EFFECT"
    BLOCKED_CONFIGURATION = "BLOCKED_CONFIGURATION"
    INVALID_TRANSITION = "INVALID_TRANSITION"


class SemanticDomainError(ValueError):
    def __init__(self, code: SemanticErrorCode, detail: str | None = None) -> None:
        self.code = code
        self.detail = detail
        super().__init__(code.value if detail is None else f"{code.value}: {detail}")


__all__ = ["SemanticDomainError", "SemanticErrorCode"]
