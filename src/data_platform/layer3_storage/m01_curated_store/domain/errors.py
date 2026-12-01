"""Payload-safe stable domain errors for L3-M01."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CuratedStoreError(Exception):
    code: str
    retryable: bool
    safe_message: str

    def __str__(self) -> str:
        return f"{self.code}: {self.safe_message}"


class IntegrityConflict(CuratedStoreError):
    def __init__(self, message: str = "immutable checksum conflict") -> None:
        super().__init__("L3-M01-INTEGRITY-CONFLICT", False, message)


class TenantMismatch(CuratedStoreError):
    def __init__(self) -> None:
        super().__init__("L3-M01-TENANT-MISMATCH", False, "tenant binding mismatch")


class ReferenceGap(CuratedStoreError):
    def __init__(self) -> None:
        super().__init__("L3-M01-REFERENCE-GAP", False, "required reference is not verified")


class ClassificationGap(CuratedStoreError):
    def __init__(self) -> None:
        super().__init__("L3-M01-CLASSIFICATION-GAP", False, "classification binding is missing")


class VisibilityConflict(CuratedStoreError):
    def __init__(self, message: str = "visibility compare-and-swap conflict") -> None:
        super().__init__("L3-M01-VISIBILITY-CONFLICT", False, message)


class HeadRegression(CuratedStoreError):
    def __init__(self) -> None:
        super().__init__("L3-M01-HEAD-REGRESSION", False, "manifest head cannot regress")


class RetryableStoreError(CuratedStoreError):
    def __init__(self) -> None:
        super().__init__("L3-M01-RETRYABLE-STORE", True, "curated store is temporarily unavailable")


__all__ = [
    "ClassificationGap",
    "CuratedStoreError",
    "HeadRegression",
    "IntegrityConflict",
    "ReferenceGap",
    "RetryableStoreError",
    "TenantMismatch",
    "VisibilityConflict",
]
