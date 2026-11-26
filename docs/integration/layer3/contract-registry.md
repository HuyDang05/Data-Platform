# Layer 3 contract registry

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

Status recorded 2026-11-20. All entries remain `DRAFT` until their owning checkpoint and external
consumer acceptance pass; registration does not imply production readiness.

| Contract | Version | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- | --- |
| `data-platform.l3.m01.curated-write` | 1.0 | L2-M04/M05/M06 adapters | L3-M01 | DRAFT | `tests/layer3/contract/curated_store/test_curated_write_v1.py` |
| `data-platform.l3.m01.curated-write-result` | 1.0 | L3-M01 | L3-M04, producer adapters | DRAFT | write contract and replay tests |
| `data-platform.l3.m01.curated-read` | 1.0 | Layer 4 | L3-M01 | DRAFT | `test_curated_read_v1.py`, authorization tests |
| `data-platform.l3.m01.curated-read-result` | 1.0 | L3-M01 | Layer 4 | DRAFT | read schema and projection tests |
| `data-platform.l3.m01.curated-visibility` | 1.0 | L3-M04 | L3-M01 | DRAFT | `test_curated_visibility_v1.py` |
| `data-platform.l3.m01.curated-visibility-result` | 1.0 | L3-M01 | L3-M04 | DRAFT | visibility replay/CAS tests |
| M08 `PublishedManifestV2` reader | 2.0 | L2-M08 | L3-M04 | DRAFT additive consumer | `tests/layer2/contract/quality_review/test_l3_manifest_reader.py` |
| M08 published manifest/head cursor reader | 2.0 | L2-M08 | L3-M04 reconciler | DRAFT additive consumer | `tests/layer2/contract/quality_review/test_l3_manifest_reader.py` |
| Canonical artifact-manifest events plus legacy published alias | 1.0 | L2-M08 | L3-M04 relay | DRAFT compatibility alias | `tests/layer2/contract/quality_review/test_l3_manifest_reader.py` |
| M04/M05/M06 safe source/evidence readers | owner versions | L2 owners | L3-M04 | DRAFT additive consumer | `tests/layer2/contract/metadata_lineage/test_source_evidence_readers.py` |
| `data-platform.l2.m07.materialization-verification` | 2.0 | L2-M07 | L3-M04 | DRAFT reference-only; payload reader remains M02-only | `tests/layer2/contract/metadata_lineage/test_source_evidence_readers.py` |
| M04 normalization curated reader | 2.0 | L2-M04 | L3-M01 | DRAFT additive consumer | `tests/layer2/contract/cleaning_normalization/test_l3_curated_reader.py` |
| M05 entity curated reader | 2.0 | L2-M05 | L3-M01 | DRAFT additive consumer | `tests/layer2/contract/entity_resolution/test_l3_curated_reader.py` |
| M06 semantic curated reader | 1.0 | L2-M06 | L3-M01 | DRAFT additive consumer | `tests/layer2/contract/semantic_enrichment/test_l3_curated_reader.py` |
| `data-platform.l2.m07.materialization-reader` (`ChunkEmbeddingMaterializationReaderV2`) | 2.0 | L2-M07 | L3-M02 | DRAFT additive (V1 unchanged) | `tests/layer2/contract/chunking_embedding/test_l3_materialization_reader_v2.py`, `test_materialization_reader_compatibility.py` |
| `data-platform.l3.m02.vector-write` | 1.0 | L3 composition (M07 V2 adapter) | L3-M02 | DRAFT | `tests/layer3/contract/vector_index/test_vector_write_v1.py` |
| `data-platform.l3.m02.vector-write-result` | 1.0 | L3-M02 | L3-M04 checkpoint, worker | DRAFT | write replay/conflict tests |
| `data-platform.l3.m02.vector-search` | 1.0 | Layer 4 | L3-M02 | DRAFT | `tests/layer3/contract/vector_index/test_vector_search_v1.py` |
| `data-platform.l3.m02.vector-search-result` | 1.0 | L3-M02 | Layer 4 | DRAFT | search contract + projection tests |
| `data-platform.l3.m02.vector-visibility` | 1.0 | L3-M04 | L3-M02 | DRAFT (L3-M04 absent) | `tests/layer3/contract/vector_index/test_vector_visibility_v1.py` |
| `data-platform.l3.m02.vector-visibility-result` | 1.0 | L3-M02 | L3-M04 | DRAFT | visibility replay/CAS tests |
| `data-platform.l3.m02.materialization-task` | 1.0 | L3-M04 router | L3-M02 worker | DRAFT | `tests/layer3/integration/vector_index/test_materialization_worker.py` |
| M05 `EntityResolutionBatchReaderV2` graph consumer | 2.0 | L2-M05 | L3-M03 | DRAFT additive (existing consumers unchanged) | `tests/layer2/contract/entity_resolution/test_l3_graph_reader.py` proves same-page typed endpoint completeness |
| M06 `SemanticBatchReaderV1` graph consumer | 1.0 | L2-M06 | L3-M03 | DRAFT additive, ACCEPTED_ONLY | `tests/layer2/contract/semantic_enrichment/test_l3_graph_reader.py` |
| `data-platform.l3.m03.graph-write` | 1.0 | M05/M06 public adapters | L3-M03 | DRAFT | `tests/layer3/contract/knowledge_graph/test_graph_write_v1.py` |
| `data-platform.l3.m03.graph-visibility` | 1.0 | L3-M04 | L3-M03 | DRAFT (L3-M04 absent) | `tests/layer3/contract/knowledge_graph/test_graph_visibility_v1.py` |
| `data-platform.l3.m03.graph-read` | 1.0 | Layer 4 | L3-M03 | DRAFT | `tests/layer3/contract/knowledge_graph/test_graph_read_v1.py` |
| `data-platform.l3.m03.graph-materialization-task` | 1.0 | L3-M04 | L3-M03 worker | DRAFT (L3-M04 absent) | `tests/layer3/contract/knowledge_graph/test_materialization_and_mapping_v1.py` |
| `data-platform.l3.m03.semantic-mapping` | 1.0 | approved mapping owner | L3-M03 | DRAFT, disabled by default | `tests/layer3/contract/knowledge_graph/test_materialization_and_mapping_v1.py` |
| `data-platform.l3.m04.manifest-intake` | 1.0 | relay/reconciler/L5 | L3-M04 | DRAFT | `tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py` |
| `data-platform.l3.m04.reference-validation-receipt` | 1.0 | L3-M04 | L3-M01/M02/M03 | DRAFT | `tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py` |
| `data-platform.l3.m04.materialization-receipt` | 1.0 | L3-M04 | L4/L5/store visibility | DRAFT | `tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py` |
| `data-platform.l3.m04.head-read` | 1.0 | L3-M04 | L4/store readers | DRAFT | `tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py` |
| `data-platform.l3.m04.lineage-read` | 1.0 | L3-M04 | L4 | DRAFT | `tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py` |
| `data-platform.l3.m04.status-query` / `resync-command` | 1.0 | L3-M04/L5 gateway | L5 gateway/L3-M04 | DRAFT | `tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py` |

`scripts/verify_contracts.py --json` passed with 70 schemas (2026-11-20, adds the four L3-M02/M07 V2 DRAFT schemas and their examples). Unknown fields/versions fail closed;
there is no compatibility promise for a future v2 until separate producer-consumer tests exist.

The local L3-M03 contract lane passes 18 focused contract/unit tests. This does not activate the
contracts: CP02 has no real L3-M04 authority and CP00/CP05 have no approved Neo4j evidence target.

The legacy M08 published-event alias may be retired only in a separately reviewed major release
after producer telemetry shows zero legacy events for the agreed retention window, every registered
consumer accepts the canonical `layer2.artifact-manifest.*.v1` family, replay fixtures no longer
contain the alias, and rollback instructions are recorded. Local normalization tests alone are not
retirement evidence.
