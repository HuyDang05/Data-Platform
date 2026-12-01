from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class ReceiptState(StrEnum):
    PENDING = "PENDING"
    PARTIAL_FAILED = "PARTIAL_FAILED"
    FAILED_INTEGRITY = "FAILED_INTEGRITY"
    COMPLETED = "COMPLETED"
    REVOKED = "REVOKED"


@dataclass(frozen=True, slots=True)
class StoreResult:
    store_module: Literal["L3-M01", "L3-M02", "L3-M03"]
    state: Literal["NOT_APPLICABLE", "PENDING", "VERIFIED", "FAILED"]
    item_count: int
    item_root: str


@dataclass(frozen=True, slots=True)
class ReceiptCandidate:
    manifest_completeness: Literal["COMPLETE", "PARTIAL"]
    required_entry_count: int
    verified_entry_count: int
    failed_entry_count: int
    omissions: dict[str, int]
    stores: tuple[StoreResult, ...]
    reference_root: str
    evidence_root: str
    lineage_root: str
    required_links_complete: bool


@dataclass(frozen=True, slots=True)
class MaterializationReceipt:
    state: ReceiptState
    candidate: ReceiptCandidate


def finalize_receipt(candidate: ReceiptCandidate) -> MaterializationReceipt:
    if not candidate.required_links_complete:
        raise ValueError("REQUIRED_LINEAGE_MISSING")
    if (
        candidate.failed_entry_count
        or candidate.verified_entry_count != candidate.required_entry_count
    ):
        raise ValueError("REQUIRED_ENTRIES_NOT_VERIFIED")
    if any(store.state not in {"VERIFIED", "NOT_APPLICABLE"} for store in candidate.stores):
        raise ValueError("STORE_NOT_VERIFIED")
    return MaterializationReceipt(ReceiptState.COMPLETED, candidate)


__all__ = [
    "MaterializationReceipt",
    "ReceiptCandidate",
    "ReceiptState",
    "StoreResult",
    "finalize_receipt",
]
