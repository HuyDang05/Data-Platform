"""Fail-closed adapters over an L3-M04 metadata/evidence client.

L3-M04 (registry, reference validation, durable checkpoint, completed receipt, current head) is not
implemented in this workspace. These adapters define how M02 consumes it and reject absent,
incomplete, cross-tenant or stale answers; without a client, composition stays WAITING_FOR_L3_M04.
"""

from __future__ import annotations

from typing import Any, Protocol

from data_platform.layer3.vector_index.domain.errors import (
    ReceiptMismatch,
    ReferenceGap,
    TenantMismatch,
)
from data_platform.layer3.vector_index.domain.identities import is_sha256
from data_platform.layer3.vector_index.ports import (
    CompletedReceipt,
    DurableCheckpoint,
    MaterializationRoute,
    ReferenceValidationResult,
)


class M04MetadataClient(Protocol):
    """The minimal L3-M04 public surface M02 needs (to be provided by L3-M04)."""

    def validate_references(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        reference_set_root: str,
        reference_ids: tuple[str, ...],
    ) -> dict[str, Any]: ...

    def read_checkpoint(self, *, route_id: str, organization_id: str) -> dict[str, Any] | None: ...

    def acknowledge_page(
        self, *, route_id: str, organization_id: str, page_number: int, item_root: str
    ) -> None: ...

    def read_receipt(self, *, organization_id: str, receipt_id: str) -> dict[str, Any] | None: ...


class M04ReferenceValidation:
    def __init__(self, client: M04MetadataClient) -> None:
        self._client = client

    def validate(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        reference_set_root: str,
        reference_ids: tuple[str, ...],
    ) -> ReferenceValidationResult:
        answer = self._client.validate_references(
            organization_id=organization_id,
            receipt_id=receipt_id,
            receipt_checksum=receipt_checksum,
            reference_set_root=reference_set_root,
            reference_ids=reference_ids,
        )
        if answer.get("organization_id") != organization_id:
            raise TenantMismatch()
        if (answer.get("receipt_id"), answer.get("receipt_checksum")) != (
            receipt_id,
            receipt_checksum,
        ):
            raise ReferenceGap("reference receipt binding mismatch")
        resolved = tuple(str(item) for item in answer.get("resolved_reference_ids", ()))
        valid = bool(answer.get("valid")) and set(reference_ids).issubset(resolved)
        return ReferenceValidationResult(valid, resolved, organization_id, answer.get("safe_code"))


class M04Checkpoint:
    def __init__(self, client: M04MetadataClient) -> None:
        self._client = client

    def load(self, route: MaterializationRoute) -> DurableCheckpoint | None:
        answer = self._client.read_checkpoint(
            route_id=route.route_id, organization_id=route.organization_id
        )
        if answer is None:
            return None
        if (
            answer.get("organization_id") != route.organization_id
            or answer.get("route_id") != route.route_id
        ):
            raise TenantMismatch()
        page = int(answer.get("last_committed_page", 0))
        if page < 0:
            raise ReferenceGap("checkpoint is invalid")
        return DurableCheckpoint(route.route_id, page, answer.get("last_item_root"))

    def acknowledge(self, route: MaterializationRoute, *, page_number: int, item_root: str) -> None:
        if page_number < 1 or not is_sha256(item_root):
            raise ValueError("checkpoint acknowledgment is invalid")
        self._client.acknowledge_page(
            route_id=route.route_id,
            organization_id=route.organization_id,
            page_number=page_number,
            item_root=item_root,
        )


class M04CompletedReceipts:
    def __init__(self, client: M04MetadataClient) -> None:
        self._client = client

    def get(self, organization_id: str, receipt_id: str) -> CompletedReceipt | None:
        answer = self._client.read_receipt(organization_id=organization_id, receipt_id=receipt_id)
        if answer is None:
            return None
        if answer.get("organization_id") != organization_id:
            raise TenantMismatch()
        try:
            receipt = CompletedReceipt(
                str(answer["organization_id"]),
                str(answer["receipt_id"]),
                str(answer["receipt_checksum"]),
                str(answer["manifest_id"]),
                int(answer["manifest_version"]),
                str(answer["manifest_checksum"]),
                str(answer["state"]),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ReceiptMismatch() from error
        if receipt.state != "COMPLETED" or not is_sha256(receipt.receipt_checksum):
            raise ReceiptMismatch()
        return receipt


__all__ = [
    "M04Checkpoint",
    "M04CompletedReceipts",
    "M04MetadataClient",
    "M04ReferenceValidation",
]
