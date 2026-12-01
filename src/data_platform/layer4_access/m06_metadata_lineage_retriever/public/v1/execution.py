"""DRAFT V1 planned metadata and lineage execution contract."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .common import (
    AuthorizationContextV1,
    ExecutionBudgetV1,
    Sha256,
    StrictContract,
    Text,
    VerifiedSnapshotBindingV1,
    VersionedRefV1,
)

ReferenceKind = Literal[
    "ARTIFACT",
    "RECORD",
    "FACT",
    "CHUNK",
    "DOCUMENT_ELEMENT",
    "GRAPH_NODE",
    "GRAPH_RELATION",
    "CITATION",
    "CATALOG_OBJECT",
    "SOURCE_REFERENCE",
]
ClaimKind = Literal[
    "PDF_CITATION",
    "MONGO_RECORD",
    "SEMANTIC_FACT",
    "VECTOR_CHUNK",
    "GRAPH_NODE",
    "GRAPH_RELATION",
    "CATALOG_METADATA",
]


class TypedReferenceV1(StrictContract):
    kind: ReferenceKind
    public_id: Text
    version: int = Field(ge=1)
    checksum: Sha256
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    evidence_reference_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    source_reference_ids: tuple[Text, ...] = Field(default=(), max_length=100)


class LineageDirectiveV1(StrictContract):
    directive_kind: Literal["LINEAGE"] = "LINEAGE"
    reference: TypedReferenceV1
    claim_kind: ClaimKind
    direction: Literal["UPSTREAM", "DOWNSTREAM", "BOTH"]
    max_depth: int = Field(ge=1, le=12)
    max_edges: int = Field(ge=1, le=12)
    limit: int = Field(ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=4096)


class CatalogDirectiveV1(StrictContract):
    directive_kind: Literal["CATALOG"] = "CATALOG"
    object_kinds: tuple[Literal["ASSET", "SOURCE", "MANIFEST", "ARTIFACT"], ...] = Field(
        min_length=1, max_length=10
    )
    field_projection: tuple[Text, ...] = Field(min_length=1, max_length=32)
    limit: int = Field(ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=4096)


ExecutionDirectiveV1 = Annotated[
    LineageDirectiveV1 | CatalogDirectiveV1, Field(discriminator="directive_kind")
]


class FilterProofV1(StrictContract):
    dimension: Literal[
        "ORGANIZATION",
        "SCOPE",
        "ASSET",
        "SOURCE",
        "DOCUMENT",
        "DOCUMENT_TYPE",
        "CLASSIFICATION",
        "FIELD",
        "ROW_POLICY",
        "PURPOSE",
    ]
    state: Literal["SUPPORTED_PRE_READ", "UNSUPPORTED", "UNPROVEN", "NOT_READY"]
    producer_ref: VersionedRefV1
    safe_detail_code: str | None = Field(default=None, max_length=128)


class ExecutionCapabilityV1(StrictContract):
    producer_ref: VersionedRefV1
    state: Literal["AVAILABLE", "DEGRADED", "NOT_READY", "UNSUPPORTED"]
    supported_operations: tuple[Literal["TRACE_LINEAGE", "READ_CATALOG"], ...]
    supported_selector_modes: tuple[Literal["CURRENT", "PINNED_MANIFEST"], ...]
    supported_anchor_kinds: tuple[ReferenceKind, ...]
    cursor_profile: Literal["DISABLED", "FULL_CONTEXT_SIGNED"]
    safe_detail_code: str | None = Field(default=None, max_length=128)


class MetadataLineageExecutionV1(StrictContract):
    contract: Literal["data-platform.l4.m06.metadata-lineage-execution.v1"] = (
        "data-platform.l4.m06.metadata-lineage-execution.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    plan_id: Text
    step_id: Text
    necessity: Literal["REQUIRED", "OPTIONAL"]
    on_failure: Literal["FAIL_PLAN", "EMIT_PARTIAL_WARNING"]
    operation: Literal["TRACE_LINEAGE", "READ_CATALOG"]
    authorization: AuthorizationContextV1
    binding: VerifiedSnapshotBindingV1
    directive: ExecutionDirectiveV1
    filter_proofs: tuple[FilterProofV1, ...] = Field(min_length=1, max_length=10)
    capability: ExecutionCapabilityV1
    budget: ExecutionBudgetV1

    @model_validator(mode="after")
    def coherent_request(self) -> Self:
        expected_failure = "FAIL_PLAN" if self.necessity == "REQUIRED" else "EMIT_PARTIAL_WARNING"
        expected_directive = "LINEAGE" if self.operation == "TRACE_LINEAGE" else "CATALOG"
        if (
            self.on_failure != expected_failure
            or self.directive.directive_kind != expected_directive
        ):
            raise ValueError("planned step is incoherent")
        if (
            self.authorization.organization_id != self.binding.organization_id
            or self.binding.scope_key not in self.authorization.permitted_scope_keys
        ):
            raise ValueError("binding is outside authorized context")
        if (
            self.operation not in self.capability.supported_operations
            or self.binding.selector_mode not in self.capability.supported_selector_modes
        ):
            raise ValueError("operation or selector is unsupported")
        if self.directive.cursor is not None and self.capability.cursor_profile == "DISABLED":
            raise ValueError("cursor is disabled")
        if (
            isinstance(self.directive, LineageDirectiveV1)
            and self.directive.reference.kind not in self.capability.supported_anchor_kinds
        ):
            raise ValueError("anchor kind is unsupported")
        return self


__all__ = [name for name in globals() if name.endswith("V1")]
