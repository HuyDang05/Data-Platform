"""L3-M04-owned authority consumed by M02: route, references, checkpoint, receipt and head.

M02 owns none of these decisions. Until L3-M04 exists, composition reports
``WAITING_FOR_L3_M04`` instead of fabricating an authority.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from data_platform.layer3_storage.m02_vector_index.public.v1 import ReferenceValidationReceiptV1


@dataclass(frozen=True, slots=True)
class MaterializationRoute:
    """One exact, materializable M08 entry routed by L3-M04 (never ``latest``)."""

    organization_id: str
    correlation_id: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    scope_key: str
    group_kind: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    producer_module: str
    reference_validation_receipt: ReferenceValidationReceiptV1
    route_id: str

    def __post_init__(self) -> None:
        if self.group_kind not in {"CHUNK_SETS", "EMBEDDING_SETS"}:
            raise ValueError("M02 materializes only CHUNK_SETS and EMBEDDING_SETS")
        if self.producer_module != "L2-M07":
            raise ValueError("M02 accepts only L2-M07 artifacts")


@dataclass(frozen=True, slots=True)
class ReferenceValidationResult:
    valid: bool
    resolved_reference_ids: tuple[str, ...]
    organization_id: str
    safe_code: str | None = None


class ReferenceValidationPort(Protocol):
    def validate(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        reference_set_root: str,
        reference_ids: tuple[str, ...],
    ) -> ReferenceValidationResult: ...


@dataclass(frozen=True, slots=True)
class DurableCheckpoint:
    route_id: str
    last_committed_page: int
    last_item_root: str | None


class CheckpointPort(Protocol):
    """Durable M04 checkpoint; acknowledgment happens after the local page commit."""

    def load(self, route: MaterializationRoute) -> DurableCheckpoint | None: ...

    def acknowledge(
        self, route: MaterializationRoute, *, page_number: int, item_root: str
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class CompletedReceipt:
    organization_id: str
    receipt_id: str
    receipt_checksum: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    state: str


class CompletedReceiptPort(Protocol):
    """Resolve an M04 receipt; only ``COMPLETED`` receipts may drive visibility."""

    def get(self, organization_id: str, receipt_id: str) -> CompletedReceipt | None: ...


__all__ = [
    "CheckpointPort",
    "CompletedReceipt",
    "CompletedReceiptPort",
    "DurableCheckpoint",
    "MaterializationRoute",
    "ReferenceValidationPort",
    "ReferenceValidationResult",
]
