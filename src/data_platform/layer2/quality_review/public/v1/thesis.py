"""Exact, read-only inputs and results of the thesis M08 quality step.

M08 never reads another module's tables.  A composition-level adapter reads
the producers' public readers (M01 run steps, M04 chunking view and record
pages, M05 V2 batch, M06 semantic batch and payloads, M07 chunk sets /
embedding sets) and hands M08 these plain immutable values; M08 rules are pure
functions over them.

A run is judged per *unit*: one document (M03 -> M04 -> M05 -> M06 -> M07) or
one record collection (M02 -> M04 -> M05 -> M06; M07 is documents-only).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

ModuleName = Literal["L2-M02", "L2-M03", "L2-M04", "L2-M05", "L2-M06", "L2-M07"]
UnitKind = Literal["DOCUMENT", "RECORDS"]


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
    #: normalized output id -> output checksum (NORMALIZED_OUTPUT evidence).
    outputs: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RecordViewV1:
    """One normalized M04 record (only VALID scalar field values are kept)."""

    output_id: str
    checksum: str
    rejected: bool
    completeness: str
    review_reasons: int = 0
    values: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RecordSetViewV1:
    """The M04 batch of one record collection read through the public V1 reader."""

    batch_id: str
    checksum: str
    resolved: bool
    error: str | None = None
    records: Mapping[str, RecordViewV1] = field(default_factory=dict)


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
    #: object_id -> checksum of every M05 object this unit's evidence may cite
    #: (the batch pages plus exact look-ups of cited objects outside the run).
    objects: Mapping[str, str] = field(default_factory=dict)
    #: Objects of ``objects`` that are *not* in this run's own M05 batches
    #: (resolved by exact look-up: another run / source produced them).
    external_ids: frozenset[str] = frozenset()
    #: Objects read from this unit's own batch pages (what it publishes).
    batch_ids: frozenset[str] = frozenset()
    #: Exact M04 output ids (kind NORMALIZED_OUTPUT) the batch members bind;
    #: record members bind derived slices and are not listed here.
    member_outputs: Mapping[str, str] = field(default_factory=dict)
    #: Target object ids of the open M05 review requirements of the batch.
    review_target_ids: frozenset[str] = frozenset()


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
    #: Exact subject / relationship object / linked entity references
    #: (``support_role`` = SUBJECT, OBJECT or LINKED).
    subjects: tuple[EvidenceRefV1, ...] = ()
    #: The derived value of ENRICHMENT_VALUE / DERIVED_ASSESSMENT artifacts
    #: (M06 payload, bound by checksum); None when the artifact has no payload.
    payload_value: Any = None
    derivation_formula: str | None = None
    conclusion_code: str | None = None
    #: Artifact ids of the facts a DERIVED_ASSESSMENT is computed from.
    fact_ids: tuple[str, ...] = ()
    #: Who produced the result: ("RULE",), ("MODEL",) or ("RULE", "MODEL").
    processors: tuple[str, ...] = ("RULE",)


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
    """One judged unit of a run: a document or a record collection."""

    asset_id: str
    display_name: str
    mime_type: str | None
    outputs: tuple[OutputRefV1, ...]
    normalized: NormalizedViewV1 | None = None
    entities: EntityViewV1 | None = None
    semantics: SemanticViewV1 | None = None
    chunks: ChunkSetViewV1 | None = None
    unit_kind: UnitKind = "DOCUMENT"
    records: RecordSetViewV1 | None = None
    #: Producer modules whose nodes are active for this asset in the snapshot
    #: (empty = the documents-only default M03-M07).
    expected_modules: tuple[str, ...] = ()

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
    #: Assets of the run that are neither documents nor record collections.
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
    "RecordSetViewV1",
    "RecordViewV1",
    "RunQualityInputV1",
    "SemanticItemV1",
    "SemanticViewV1",
    "UnitKind",
]
