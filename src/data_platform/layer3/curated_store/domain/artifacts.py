"""Immutable curated artifact and object aggregates."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from re import fullmatch

from .fields import CuratedField


class ArtifactState(StrEnum):
    MATERIALIZING = "MATERIALIZING"
    VERIFIED = "VERIFIED"
    FAILED_INTEGRITY = "FAILED_INTEGRITY"


@dataclass(frozen=True, slots=True)
class CuratedArtifactVersion:
    organization_id: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    group_kind: str
    producer_module: str
    expected_item_count: int
    expected_root: str
    state: ArtifactState = ArtifactState.MATERIALIZING
    verified_item_count: int | None = None
    verified_root: str | None = None

    def __post_init__(self) -> None:
        if self.artifact_version < 1 or self.expected_item_count < 0:
            raise ValueError("artifact version/count is invalid")
        if not fullmatch(r"[0-9a-f]{64}", self.artifact_checksum):
            raise ValueError("artifact checksum must be sha256")
        if self.group_kind not in {
            "NORMALIZED_RECORDS",
            "NORMALIZED_TEXT",
            "ENTITY_RESOLUTION",
            "SEMANTIC_ARTIFACTS",
        }:
            raise ValueError("unknown artifact group")
        expected_producer = {
            "NORMALIZED_RECORDS": "L2-M04",
            "NORMALIZED_TEXT": "L2-M04",
            "ENTITY_RESOLUTION": "L2-M05",
            "SEMANTIC_ARTIFACTS": "L2-M06",
        }[self.group_kind]
        if self.producer_module != expected_producer:
            raise ValueError("artifact group and producer differ")

    def verify(self, item_count: int, root: str) -> CuratedArtifactVersion:
        if self.state is not ArtifactState.MATERIALIZING:
            raise ValueError("artifact terminal state is immutable")
        if item_count != self.expected_item_count or root != self.expected_root:
            raise ValueError("artifact count/root mismatch")
        return replace(
            self, state=ArtifactState.VERIFIED, verified_item_count=item_count, verified_root=root
        )

    def fail_integrity(self) -> CuratedArtifactVersion:
        if self.state is not ArtifactState.MATERIALIZING:
            raise ValueError("artifact terminal state is immutable")
        return replace(self, state=ArtifactState.FAILED_INTEGRITY)


@dataclass(frozen=True, slots=True)
class CuratedRecord:
    organization_id: str
    collection: str
    record_key: str
    version: int
    fields: tuple[tuple[str, CuratedField], ...]
    artifact_id: str
    artifact_version: int
    record_checksum: str


@dataclass(frozen=True, slots=True)
class CuratedDocumentElement:
    organization_id: str
    document_id: str
    element_id: str
    version: int
    reading_order: int
    text: str
    text_checksum: str
    citation_locator: tuple[tuple[str, object], ...]
    artifact_id: str
    artifact_version: int

    def __post_init__(self) -> None:
        if self.version < 1 or self.reading_order < 1 or not self.citation_locator:
            raise ValueError("document element identity/order/locator is invalid")


@dataclass(frozen=True, slots=True)
class AcceptedSemanticFact:
    organization_id: str
    fact_id: str
    fact_key: str
    version: int
    predecessor_fact_id: str | None
    value: object
    subject_ids: tuple[str, ...]
    processors: tuple[str, ...]
    confidence_bp: int
    disposition: str
    acceptance_basis: str
    review_receipt_reference: str | None
    evidence_reference_ids: tuple[str, ...]
    artifact_checksum: str

    def __post_init__(self) -> None:
        if self.disposition != "ACCEPTED":
            raise ValueError("only ACCEPTED semantic facts may materialize")
        if self.version < 1 or (self.version > 1 and not self.predecessor_fact_id):
            raise ValueError("semantic fact successor lineage is incomplete")
        if not self.subject_ids or len(set(self.subject_ids)) != len(self.subject_ids):
            raise ValueError("semantic fact subjects must be non-empty and unique")
        if not self.processors or not set(self.processors).issubset({"RULE", "MODEL"}):
            raise ValueError("semantic fact processor basis is invalid")
        if not 0 <= self.confidence_bp <= 10_000:
            raise ValueError("semantic fact confidence is invalid")
        if not self.evidence_reference_ids:
            raise ValueError("semantic fact evidence is required")
        if self.acceptance_basis not in {"MACHINE", "HUMAN_REVIEWED"}:
            raise ValueError("semantic fact acceptance basis is invalid")
        if self.acceptance_basis == "HUMAN_REVIEWED" and not self.review_receipt_reference:
            raise ValueError("human-reviewed fact requires a review receipt")


__all__ = [
    "AcceptedSemanticFact",
    "ArtifactState",
    "CuratedArtifactVersion",
    "CuratedDocumentElement",
    "CuratedRecord",
]
