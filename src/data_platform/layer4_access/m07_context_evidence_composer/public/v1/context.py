"""DRAFT V1 provisional composed context for M08 POST review."""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self

from pydantic import Field, model_validator

from .common import (
    Classification,
    SafeErrorV1,
    Sha256,
    SnapshotBindingV1,
    StrictContract,
    Text,
    VersionedRefV1,
)

EvidenceKind = Literal[
    "STRUCTURED_ITEM",
    "SEMANTIC_FACT",
    "SEMANTIC_CHUNK",
    "GRAPH_NODE",
    "GRAPH_RELATION",
    "GRAPH_PATH",
    "LINEAGE_CHAIN",
    "CITATION_SOURCE",
]
ContentStatus = Literal[
    "ANSWERED",
    "PARTIAL",
    "NO_MATCH",
    "INSUFFICIENT_EVIDENCE",
    "NEEDS_DISAMBIGUATION",
    "NOT_APPLICABLE",
]
ExecutionDisposition = Literal[
    "COMPOSED",
    "REQUIRED_DEPENDENCY_BLOCKED",
    "INTEGRITY_REJECTED",
    "POLICY_CONCEAL_REQUIRED",
    "DEADLINE_EXCEEDED",
]


class EvidenceV1(StrictContract):
    evidence_id: Sha256
    kind: EvidenceKind
    step_id: Text
    step_ordinal: int = Field(ge=1, le=16)
    binding_ref: Text
    public_id: Text
    public_version: int = Field(ge=1)
    public_checksum: Sha256
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    classification: Classification
    payload: dict[str, Any]


class AssertionV1(StrictContract):
    assertion_id: Sha256
    step_id: Text
    binding_ref: Text
    claim_kind: Literal[
        "STRUCTURED_FIELD",
        "ACCEPTED_FACT",
        "DOCUMENT_STATEMENT",
        "SEMANTIC_RELEVANCE",
        "GRAPH_RELATION",
        "CATALOG_METADATA",
        "CONDITIONAL_POLICY",
    ]
    subject_id: Text
    predicate: Text
    statement: Text
    typed_value: Any = None
    wording_strength: Literal["FACTUAL", "CONDITIONAL", "RELEVANCE_ONLY", "GAP_ONLY"]
    support_ids: tuple[Sha256, ...] = Field(default=(), max_length=100)
    citation_ids: tuple[Sha256, ...] = Field(default=(), max_length=100)
    source_ids: tuple[Sha256, ...] = Field(default=(), max_length=100)
    lineage_completeness: Literal["COMPLETE", "PARTIAL", "MISSING", "NOT_APPLICABLE"]
    gap_codes: tuple[Text, ...] = Field(default=(), max_length=100)
    conflict_group_ids: tuple[Sha256, ...] = Field(default=(), max_length=100)


class SupportLinkV1(StrictContract):
    assertion_id: Sha256
    evidence_id: Sha256
    role: Literal["PROVES", "CITES", "SOURCES", "CONTEXT_ONLY"]


class ConflictV1(StrictContract):
    conflict_id: Sha256
    binding_ref: Text
    subject_id: Text
    predicate: Text
    reason: Literal["VALUE_MISMATCH", "FIELD_STATE_MISMATCH", "WORDING_MISMATCH", "VERSION_HISTORY"]
    material: bool
    assertion_ids: tuple[Sha256, ...] = Field(min_length=2, max_length=100)
    evidence_ids: tuple[Sha256, ...] = Field(min_length=2, max_length=100)


class RedactionAddressV1(StrictContract):
    address_id: Sha256
    target_kind: Literal["EVIDENCE", "ASSERTION", "CITATION", "SOURCE", "WARNING", "ERROR"]
    target_id: Text
    json_pointer: Annotated[str, Field(pattern=r"^/", max_length=2048)]
    classification: Classification
    obligation_code: Annotated[str, Field(max_length=128)] | None = None
    action_domain: Literal["MASK_OR_DROP"] = "MASK_OR_DROP"


class ComposedContextV1(StrictContract):
    contract: Literal["data-platform.l4.m07.composed-context.v1"] = (
        "data-platform.l4.m07.composed-context.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    authorization_context_fingerprint: Sha256 | None = None
    contract_checksum: Sha256 | None = None
    plan_id: Text
    policy: VersionedRefV1
    bindings: tuple[SnapshotBindingV1, ...] = Field(min_length=1, max_length=4)
    rule_profile: VersionedRefV1
    template_profile: VersionedRefV1
    content_status: ContentStatus
    execution_disposition: ExecutionDisposition
    evidence: tuple[EvidenceV1, ...] = Field(default=(), max_length=500)
    assertions: tuple[AssertionV1, ...] = Field(default=(), max_length=500)
    support_links: tuple[SupportLinkV1, ...] = Field(default=(), max_length=2000)
    conflicts: tuple[ConflictV1, ...] = Field(default=(), max_length=500)
    redaction_addresses: tuple[RedactionAddressV1, ...] = Field(default=(), max_length=5000)
    warning_codes: tuple[
        Annotated[str, Field(pattern=r"^L4-M07-[A-Z0-9-]+$", max_length=128)], ...
    ] = Field(default=(), max_length=64)
    safe_error: SafeErrorV1 | None = None
    output_fingerprint: Sha256

    @model_validator(mode="after")
    def coherent_graph(self) -> Self:
        if self.execution_disposition == "COMPOSED":
            if self.content_status == "NOT_APPLICABLE" or self.safe_error is not None:
                raise ValueError("composed output needs content status and no safe error")
        elif self.content_status != "NOT_APPLICABLE" or self.safe_error is None:
            raise ValueError("terminal disposition needs NOT_APPLICABLE and safe error")
        evidence_ids = {item.evidence_id for item in self.evidence}
        assertion_ids = {item.assertion_id for item in self.assertions}
        if len(evidence_ids) != len(self.evidence) or len(assertion_ids) != len(self.assertions):
            raise ValueError("evidence and assertion IDs must be unique")
        for link in self.support_links:
            if link.assertion_id not in assertion_ids or link.evidence_id not in evidence_ids:
                raise ValueError("support link target does not exist")
        if len(set(self.warning_codes)) != len(self.warning_codes):
            raise ValueError("warning codes must be unique")
        address_ids = {item.address_id for item in self.redaction_addresses}
        if len(address_ids) != len(self.redaction_addresses):
            raise ValueError("redaction address IDs must be unique")
        for address in self.redaction_addresses:
            if address.target_kind in {"EVIDENCE", "CITATION", "SOURCE"}:
                if address.target_id not in evidence_ids:
                    raise ValueError("redaction evidence target does not exist")
            elif address.target_kind == "ASSERTION":
                if address.target_id not in assertion_ids:
                    raise ValueError("redaction assertion target does not exist")
            elif address.target_kind == "WARNING":
                if address.target_id not in self.warning_codes:
                    raise ValueError("redaction warning target does not exist")
            elif self.safe_error is None or address.target_id != self.safe_error.code:
                raise ValueError("redaction error target does not exist")
        return self


__all__ = [
    "AssertionV1",
    "ComposedContextV1",
    "ConflictV1",
    "ContentStatus",
    "EvidenceKind",
    "EvidenceV1",
    "ExecutionDisposition",
    "RedactionAddressV1",
    "SupportLinkV1",
]
