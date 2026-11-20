# Layer 3 contract registry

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

`scripts/verify_contracts.py --json` passed with 70 schemas (2026-11-20, adds the four L3-M02/M07 V2 DRAFT schemas and their examples). Unknown fields/versions fail closed;
there is no compatibility promise for a future v2 until separate producer-consumer tests exist.
