"""Governed knowledge response V1 contract with referential validation."""

from __future__ import annotations

from typing import Any, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from .common import Identifier, OrganizationId, SafeCode, Sha256, StrictContract


class PolicyDecisionRefV1(StrictContract):
    decision_id: Identifier
    policy_id: Identifier
    policy_version: str = Field(min_length=1, max_length=128)
    policy_checksum: Sha256


class SnapshotBindingV1(StrictContract):
    organization_id: OrganizationId
    scope_key: Identifier
    manifest_id: Identifier
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Identifier
    receipt_checksum: Sha256


class EvidenceV1(StrictContract):
    evidence_id: Identifier
    kind: Literal["CURATED", "VECTOR", "GRAPH", "LINEAGE"]
    artifact_id: Identifier
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256


class CitationV1(StrictContract):
    citation_id: Identifier
    evidence_id: Identifier
    locator_type: Literal["PAGE", "LINE", "SPAN", "RECORD", "PATH"]
    locator: dict[str, Any]

    @model_validator(mode="after")
    def safe_locator(self) -> Self:
        allowed = {
            "PAGE": {"document_id", "page"},
            "LINE": {"document_id", "line_start", "line_end"},
            "SPAN": {"document_id", "start", "end", "offset_unit"},
            "RECORD": {"record_id"},
            "PATH": {"path_id"},
        }[self.locator_type]
        if set(self.locator) != allowed:
            raise ValueError("locator shape disagrees with locator_type")
        return self


class KnowledgeResultV1(StrictContract):
    result_id: Identifier
    result_type: Literal["FACT", "CHUNK", "PATH"]
    scope_key: Identifier
    manifest_id: Identifier
    payload: dict[str, Any]
    evidence_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=50)
    citation_ids: tuple[Identifier, ...] = Field(default=(), max_length=50)


class GovernedKnowledgeResponseV1(StrictContract):
    contract: Literal["data-platform.l4.m01.governed-knowledge-response.v1"] = (
        "data-platform.l4.m01.governed-knowledge-response.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: UUID
    correlation_id: UUID
    policy_decision: PolicyDecisionRefV1
    snapshot_bindings: tuple[SnapshotBindingV1, ...] = Field(min_length=1, max_length=16)
    status: Literal[
        "ANSWERED", "PARTIAL", "NO_MATCH", "INSUFFICIENT_EVIDENCE", "NEEDS_DISAMBIGUATION"
    ]
    results: tuple[KnowledgeResultV1, ...] = Field(default=(), max_length=100)
    evidence: tuple[EvidenceV1, ...] = Field(default=(), max_length=500)
    citations: tuple[CitationV1, ...] = Field(default=(), max_length=500)
    masked_fields: tuple[str, ...] = Field(default=(), max_length=100)
    warnings: tuple[SafeCode, ...] = Field(default=(), max_length=50)
    next_cursor: str | None = Field(default=None, min_length=1, max_length=4096)

    @model_validator(mode="after")
    def coherent_response(self) -> Self:
        if self.status in {"ANSWERED", "PARTIAL"} and not self.results:
            raise ValueError("successful status requires results")
        if self.status in {"NO_MATCH", "NEEDS_DISAMBIGUATION"} and self.results:
            raise ValueError("empty status cannot contain results")
        scopes = [item.scope_key for item in self.snapshot_bindings]
        if len(scopes) != len(set(scopes)):
            raise ValueError("snapshot scopes must be unique")
        manifests = {(item.scope_key, item.manifest_id) for item in self.snapshot_bindings}
        evidence_ids = {item.evidence_id for item in self.evidence}
        citation_ids = {item.citation_id for item in self.citations}
        if len(evidence_ids) != len(self.evidence) or len(citation_ids) != len(self.citations):
            raise ValueError("evidence and citation identifiers must be unique")
        if any(item.evidence_id not in evidence_ids for item in self.citations):
            raise ValueError("citation references missing evidence")
        for result in self.results:
            if (
                (result.scope_key, result.manifest_id) not in manifests
                or not set(result.evidence_ids).issubset(evidence_ids)
                or not set(result.citation_ids).issubset(citation_ids)
            ):
                raise ValueError("result contains an invalid snapshot/evidence reference")
        return self


__all__ = [name for name in globals() if name.endswith("V1")]
