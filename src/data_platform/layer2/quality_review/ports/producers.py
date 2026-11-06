from typing import Protocol


class ProducerReader(Protocol):
    def read_sealed_set(self, organization_id: str, reference_id: str) -> object: ...
    def resolve_evidence(self, organization_id: str, reference_id: str) -> object: ...


__all__ = ["ProducerReader"]
