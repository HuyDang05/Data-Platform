"""Exact, read-only inputs and results of the thesis M08 quality step.

M08 never reads another module's tables.  A composition-level adapter reads
the producers' public readers (M01 run steps, M04 chunking view, M05 V2 batch,
M06 semantic batch, M07 chunk sets / embedding sets) and hands M08 these plain
immutable values; M08 rules are pure functions over them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

ModuleName = Literal["L2-M02", "L2-M03", "L2-M04", "L2-M05", "L2-M06", "L2-M07"]


@dataclass(frozen=True, slots=True)
class OutputRefV1:
    """One M01 step output of the run (exact id, kind, version and checksum)."""

    node_key: str
    module: str
    artifact_kind: str
    artifact_id: str
    version: int
    checksum: str
    state: str = "SUCCEEDED"


@dataclass(frozen=True, slots=True)
class NormalizedViewV1:
    """The M04 batch of one document as the M07 chunking view exposes it."""

    batch_id: str
    checksum: str
    resolved: bool
    error: str | None = None
    #: element_id -> normalized text (the evidence identity M06 and M07 cite).
    elements: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EntityViewV1:
    batch_id: str
    checksum: str
    resolved: bool
    error: str | None = None
    member_count: int = 0
    snapshot_count: int = 0
    relation_count: int = 0
    review_requirement_count: int = 0
    #: object_id -> checksum of every M05 object this document's evidence may
    #: cite (the batch pages plus exact look-ups of cited global relations).
    objects: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EvidenceRefV1:
    owner: str
    kind: str
    object_id: str
    checksum: str
    support_role: str | None = None


@dataclass(frozen=True, slots=True)
class SemanticItemV1:
    artifact_id: str
    logical_id: str
    version: int
    artifact_kind: str
    checksum: str
    disposition: str
    acceptance_basis: str | None = None
    semantic_key: str | None = None
    decision_score_bp: int | None = None
    support_coverage_bp: int | None = None
    reason_codes: tuple[str, ...] = ()
    evidence: tuple[EvidenceRefV1, ...] = ()


@dataclass(frozen=True, slots=True)
class SemanticViewV1:
    batch_id: str
    collection_root: str
    resolved: bool
    error: str | None = None
    counts: Mapping[str, int] = field(default_factory=dict)
    items: tuple[SemanticItemV1, ...] = ()
    #: The producing M06 step (binds review outcomes to the exact batch).
    run_id: str | None = None
    step_id: str | None = None
    input_root: str | None = None


@dataclass(frozen=True, slots=True)
class ChunkLineV1:
    element_id: str
    role: str
    text: str
    render_start: int
    render_end: int
    source_start: int
    source_end: int
    masked: int = 0


@dataclass(frozen=True, slots=True)
class ChunkViewV1:
    chunk_id: str
    ordinal: int
    text: str
    token_count: int
    oversized: bool
    content_checksum: str
    lines: tuple[ChunkLineV1, ...] = ()
    semantic_dependency_ids: tuple[str, ...] = ()
    citation_coverage_bp: int | None = None
    source_coverage_bp: int | None = None
    #: Decoded FLOAT32 vector of the current DENSE set (None when absent).
    dense: tuple[float, ...] | None = None
    #: (term index, weight) pairs of the current LEXICAL set (None when absent).
    lexical: tuple[tuple[int, float], ...] | None = None


@dataclass(frozen=True, slots=True)
class ChunkSetViewV1:
    chunk_set_id: str
    collection_root: str
    resolved: bool
    error: str | None = None
    #: The per-document "current" pointer of M07 names this set.
    current: bool = False
    source_batch_id: str | None = None
    asset_id: str | None = None
    chunk_ids: tuple[str, ...] = ()
    chunks: tuple[ChunkViewV1, ...] = ()


@dataclass(frozen=True, slots=True)
class DocumentInputV1:
    asset_id: str
    display_name: str
    mime_type: str | None
    outputs: tuple[OutputRefV1, ...]
    normalized: NormalizedViewV1 | None = None
    entities: EntityViewV1 | None = None
    semantics: SemanticViewV1 | None = None
    chunks: ChunkSetViewV1 | None = None

    def output(self, module: str) -> OutputRefV1 | None:
        return next((item for item in self.outputs if item.module == module), None)


@dataclass(frozen=True, slots=True)
class EmbeddingSetViewV1:
    kind: Literal["LEXICAL", "DENSE"]
    embedding_set_id: str
    execution_kind: str
    representation: str
    dimension: int
    vector_count: int
    profile_fingerprint: str
    collection_root: str
    chunk_set_ids: tuple[str, ...]
    #: LEXICAL vocabulary size (term indexes must be below it).
    vocabulary_size: int | None = None


@dataclass(frozen=True, slots=True)
class RunQualityInputV1:
    organization_id: str
    run_id: str
    root_run_id: str
    snapshot_id: str
    snapshot_checksum: str
    policy_id: str
    #: RUN_OUTPUT_SET handed over by M01 and the digest re-derived from the run.
    expected_output_set_checksum: str
    derived_output_set_checksum: str
    documents: tuple[DocumentInputV1, ...]
    #: (node_key, semantic effect key) of every step of the run.
    step_effects: tuple[tuple[str, str], ...] = ()
    #: Steps of the run that are not SUCCEEDED/SKIPPED (none are expected).
    unfinished_steps: tuple[str, ...] = ()
    embedding_sets: tuple[EmbeddingSetViewV1, ...] = ()
    #: Assets of the run that are not documents (M07 is documents-only).
    other_assets: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class QualityRunCommandV1:
    organization_id: str
    run_id: UUID
    step_run_id: UUID
    snapshot_id: UUID
    effect_key: str
    output_set_id: UUID
    output_set_checksum: str


@dataclass(frozen=True, slots=True)
class QualityRunResultV1:
    organization_id: str
    report_id: str
    gate: Literal["PASS", "REVIEW_REQUIRED", "FAIL"]
    content_score_bp: int | None
    manifest_id: str | None
    manifest_checksum: str | None
    completeness: str | None
    reason_code: str | None = None
    created: bool = True


__all__ = [
    "ChunkLineV1",
    "ChunkSetViewV1",
    "ChunkViewV1",
    "DocumentInputV1",
    "EmbeddingSetViewV1",
    "EntityViewV1",
    "EvidenceRefV1",
    "NormalizedViewV1",
    "OutputRefV1",
    "QualityRunCommandV1",
    "QualityRunResultV1",
    "RunQualityInputV1",
    "SemanticItemV1",
    "SemanticViewV1",
]
