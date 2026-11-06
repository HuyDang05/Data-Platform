"""Durable exact evidence locator store and public reader composition."""

from data_platform.layer2.cleaning_normalization.application.queries.resolve_evidence_v2 import (
    ResolveEvidenceV2,
)
from data_platform.layer2.cleaning_normalization.public.v2 import EvidenceSliceV1


class InMemoryDurableEvidenceStore:
    def __init__(self) -> None:
        self._values: dict[tuple[str, str, int, str], EvidenceSliceV1] = {}
        self._grants: set[tuple[str, str, str]] = set()

    def put(self, value: EvidenceSliceV1, *, object_id: str, version: int) -> None:
        self._values[(value.organization_id, object_id, version, value.slice_checksum)] = value

    def grant(self, organization_id: str, consumer_module: str, object_id: str) -> None:
        self._grants.add((organization_id, consumer_module, object_id))

    def get_evidence(
        self, organization_id: str, object_id: str, version: int, checksum: str
    ) -> EvidenceSliceV1 | None:
        return self._values.get((organization_id, object_id, version, checksum))

    def is_authorized(self, organization_id: str, consumer_module: str, object_id: str) -> bool:
        return (organization_id, consumer_module, object_id) in self._grants


def build_evidence_reader(store: InMemoryDurableEvidenceStore) -> ResolveEvidenceV2:
    return ResolveEvidenceV2(store)


__all__ = ["InMemoryDurableEvidenceStore", "build_evidence_reader"]
