# Layer 2 dependency graph

This graph states delivery dependencies, not permission to import another module's internals.
Every edge crosses a versioned `public` contract.

```text
L2-M01 Processing Workflow Orchestrator
  +--> L2-M02 Database, API & MCP Ingestion --------+
  +--> L2-M03 Document Extraction ----+--> L2-M04 Cleaning & Normalization
                                                +--> L2-M05 Entity Resolution -----+
                                                +--> L2-M06 Semantic Enrichment ---+--> L2-M08 Quality Validation & Review
                                                +--> L2-M07 Chunking & Embedding ---+
```

Canonical order: **M01 → M02/M03 → M04 → M05/M06/M07 → M08**. The Layer 3 artifact boundary
is an outbound port used to stage and commit immutable results. It is not a ninth Layer 2 module,
does not reverse these dependencies and does not define long-term catalog/search/vector schemas.

M02 receives provider-neutral `INGEST_RECORDS` commands from M01. Its canonical boundary covers
database, REST/OpenAPI and read-only MCP records; only MongoDB currently reads through Layer 1's
public `StructuredAssetReadRequestV2`/`StructuredBatchV2` boundary. M02 owns `RawEnvelopeV1`, ingestion
checkpoints and the committed-batch reader. M04 may consume those envelopes only through
`RawEnvelopeBatchReaderV1`; it may not import M02 repositories/content adapters. M02 does not call
the Layer 3 artifact port.

M03 receives only an M01 `ProcessingStepCommandV1` targeted to `L2-M03`, then reads a published
Google Drive file through Layer 1's public immutable file-reader v2. M03 owns raw-file verification,
parser provenance, `DocumentVersionV1`, ordered `DocumentElementV1`, `CitationLocatorV1`, extraction
checkpoints and the complete sealed-root reader. M04 may consume only that reader and must preserve
the M03 citation/source/raw/parser lineage; it may not import M03 repositories, parsers or content
adapters. M04 owns normalization, and M06 owns semantic enrichment—neither meaning belongs to M03.

The M03→M04 edge is locally contract-tested but does not mark CP-L2-02 PASS. Downstream M06 citation
lineage is `M06 result → M04 normalized element → M03 element/citation → immutable raw file and
published source binding`.

M06 is profile-aware. `RULE_ONLY` requires the exact M04 batch/evidence edge; entity-linked profiles
also require the exact M05 batch/member/relation edge. Model modes additionally require an immutable
M06 profile binding and never add a provider-to-domain import. M06 emits an intermediate sealed
semantic batch to M07 and review requirements to the aggregate M08 node; M08 remains the final
review/quality owner and can return immutable outcomes through public contracts.

M07 is input-profile-aware. `DOCUMENT_TEXT` consumes the exact M04 normalized/evidence boundary and
does not wait for M06. `RECORD_TEXT` additionally requires a versioned field-serialization assignment.
`SEMANTIC_TEXT` is disabled by default and adds an exact accepted-only M06 batch dependency; review or
ACL changes invalidate the dependent generation. M07 emits intermediate chunk/citation/embedding
references to M08 and stages encrypted vector payload through the artifact port. It never owns a
vector index or final publication.

Local edge evidence (2026-11-06): M04 V2 exposes ordered chunking elements and exact evidence;
M06 V1 exposes accepted semantic artifacts with optional `HUMAN_REVIEWED` basis; M01 V2 binds the
M07 input/policy/profile/access roles; M07 emits only sealed references for M08. Contract fixtures
are in `tests/layer2/contract/*/test_m07_*` and deterministic boundary evidence is in
`evidence/l2-m07-chunking-embedding-2026-11-06.md`. Rework invalidates generation/input-root/fence;
it creates an immutable successor and never mutates a prior set. These local links do not prove a
real model, live transports, the M08 owner runtime or final publication.

M08 consumes only exact public producer sets and M01 generation/fence state. It evaluates the
QR-001..016 bundle, owns human review/effect/wait-set state, composes an accepted-view manifest and
calls the shared final-publication V3 port. Outcomes flow back through M05/M06/M07 public V2 owner
contracts; reevaluation/final completion flow back through M01 V2. L5 uses M08 public readers and
commands only. The V3 adapter is outbound and does not grant Layer 3 ownership to M08.

Local M08 evidence proves these edges and tenant/reference bindings. Remaining blockers are real
PostgreSQL/broker/object-store operation, independent load/chaos gates and a real Layer 3 consumer;
see `evidence/l2-m08-quality-review-publication-2026-11-06.md`.

