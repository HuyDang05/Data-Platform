"""Resolve durable exact evidence for authorized downstream consumers."""

from typing import Protocol

from data_platform.layer2.cleaning_normalization.domain.canonicalization import checksum
from data_platform.layer2.cleaning_normalization.public.v2 import (
    EvidenceReadRequestV1,
    EvidenceReadResponseV1,
    EvidenceSliceV1,
)


class DurableEvidenceStore(Protocol):
    def get_evidence(
        self, organization_id: str, object_id: str, version: int, checksum: str
    ) -> EvidenceSliceV1 | None: ...

    def is_authorized(self, organization_id: str, consumer_module: str, object_id: str) -> bool: ...


class ResolveEvidenceV2:
    def __init__(self, store: DurableEvidenceStore) -> None:
        self._store = store

    def __call__(self, request: EvidenceReadRequestV1) -> EvidenceReadResponseV1:
        slices: list[EvidenceSliceV1] = []
        for reference in request.evidence_refs:
            if reference.organization_id != request.organization_id:
                raise PermissionError("evidence organization mismatch")
            if not self._store.is_authorized(
                request.organization_id, request.consumer_module, reference.object_id
            ):
                raise PermissionError("evidence reference is not authorized")
            value = self._store.get_evidence(
                request.organization_id,
                reference.object_id,
                reference.version,
                reference.checksum,
            )
            if value is None or value.slice_checksum != reference.checksum:
                raise ValueError("evidence reference cannot be resolved exactly")
            slices.append(value)
        return EvidenceReadResponseV1(
            organization_id=request.organization_id,
            slices=tuple(slices),
            response_root=checksum(
                "L2-M04-EVIDENCE-RESPONSE-V2", tuple(item.slice_checksum for item in slices)
            ),
        )


__all__ = ["DurableEvidenceStore", "ResolveEvidenceV2"]
