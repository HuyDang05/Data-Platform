"""Exact typed reference identities."""

from dataclasses import dataclass
from enum import StrEnum

from .values import require_checksum, require_text


class ReferenceKind(StrEnum):
    ARTIFACT = "ARTIFACT"
    RECORD = "RECORD"
    FACT = "FACT"
    CHUNK = "CHUNK"
    DOCUMENT_ELEMENT = "DOCUMENT_ELEMENT"
    GRAPH_NODE = "GRAPH_NODE"
    GRAPH_RELATION = "GRAPH_RELATION"
    CITATION = "CITATION"
    CATALOG_OBJECT = "CATALOG_OBJECT"
    SOURCE_REFERENCE = "SOURCE_REFERENCE"


@dataclass(frozen=True, slots=True, order=True)
class ExactReference:
    kind: ReferenceKind | str
    public_id: str
    version: int
    checksum: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", ReferenceKind(self.kind))
        require_text(self.public_id, "reference id")
        if self.version < 1:
            raise ValueError("reference version must be positive")
        require_checksum(self.checksum, "reference checksum")


@dataclass(frozen=True, slots=True)
class TypedReference:
    reference: ExactReference
    artifact: ExactReference
    evidence_reference_ids: tuple[str, ...] = ()
    source_reference_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.artifact.kind is not ReferenceKind.ARTIFACT:
            raise ValueError("artifact reference must use ARTIFACT kind")
        if len(self.evidence_reference_ids) != len(set(self.evidence_reference_ids)) or len(
            self.source_reference_ids
        ) != len(set(self.source_reference_ids)):
            raise ValueError("reference pointers must be unique")


__all__ = ["ExactReference", "ReferenceKind", "TypedReference"]
