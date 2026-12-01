"""Immutable retrieval step values and modality invariants."""

from dataclasses import dataclass
from enum import StrEnum

from .filters import FilterSet


class StepModality(StrEnum):
    STRUCTURED = "STRUCTURED"
    LEXICAL = "LEXICAL"
    DENSE = "DENSE"
    GRAPH = "GRAPH"
    LINEAGE = "LINEAGE"


class Necessity(StrEnum):
    REQUIRED = "REQUIRED"
    OPTIONAL = "OPTIONAL"


class FailureBehavior(StrEnum):
    FAIL_PLAN = "FAIL_PLAN"
    EMIT_PARTIAL_WARNING = "EMIT_PARTIAL_WARNING"


class OutputKind(StrEnum):
    ENTITY_REF = "ENTITY_REF"
    FACT_REF = "FACT_REF"
    CHUNK_REF = "CHUNK_REF"
    GRAPH_PATH_REF = "GRAPH_PATH_REF"
    EVIDENCE_REF = "EVIDENCE_REF"
    SOURCE_REF = "SOURCE_REF"


@dataclass(frozen=True, slots=True)
class StepLimits:
    top_k: int | None = None
    page_size: int | None = None
    max_hops: int | None = None
    max_nodes: int | None = None
    lineage_limit: int | None = None
    lineage_max_edges: int | None = None
    fan_out: int | None = None


@dataclass(frozen=True, slots=True)
class ProfileBinding:
    profile_root: str
    model_id: str | None = None
    model_revision: str | None = None
    vocabulary_root: str | None = None


@dataclass(frozen=True, slots=True)
class StepDraft:
    modality: StepModality
    necessity: Necessity
    reason_code: str
    binding_ref: str
    input_anchor_kind: str
    input_anchor_id: str
    filters: FilterSet
    output_kind: OutputKind
    limits: StepLimits
    depends_on_ordinals: tuple[int, ...] = ()
    profile: ProfileBinding | None = None

    def __post_init__(self) -> None:
        if not self.binding_ref or not self.input_anchor_id or len(self.depends_on_ordinals) > 4:
            raise ValueError("step draft has invalid identity or dependencies")
        if (self.modality in {StepModality.LEXICAL, StepModality.DENSE}) != (
            self.profile is not None
        ):
            raise ValueError("only lexical and dense drafts carry profiles")


@dataclass(frozen=True, slots=True)
class RetrievalStep:
    step_id: str
    ordinal: int
    modality: StepModality
    necessity: Necessity
    reason_code: str
    binding_ref: str
    depends_on: tuple[str, ...]
    input_anchor_kind: str
    input_anchor_id: str
    filters: FilterSet
    output_kind: OutputKind
    limits: StepLimits
    timeout_ms: int
    on_failure: FailureBehavior
    profile: ProfileBinding | None = None

    def __post_init__(self) -> None:
        if self.ordinal < 1 or self.timeout_ms < 1 or not self.step_id:
            raise ValueError("step ordinal, timeout and id must be positive")
        if self.necessity == Necessity.REQUIRED and self.on_failure != FailureBehavior.FAIL_PLAN:
            raise ValueError("required steps must fail the plan")
        if (
            self.necessity == Necessity.OPTIONAL
            and self.on_failure != FailureBehavior.EMIT_PARTIAL_WARNING
        ):
            raise ValueError("optional steps must emit a partial warning")
        if (self.modality in {StepModality.LEXICAL, StepModality.DENSE}) != (
            self.profile is not None
        ):
            raise ValueError("only lexical and dense steps carry profiles")


__all__ = [
    "FailureBehavior",
    "Necessity",
    "OutputKind",
    "ProfileBinding",
    "RetrievalStep",
    "StepDraft",
    "StepLimits",
    "StepModality",
]
